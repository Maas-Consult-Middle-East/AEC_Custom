# Copyright (c) 2026, Salman Adayatt and contributors
# For license information, please see license.txt
import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate, nowdate
from aec_custom.attendance_rules import attendance_datetime, attendance_period, periods_overlap


def _signature(sheet):
    header = tuple(str(sheet.get(key) or "") for key in ("supervisor", "sheet_date", "project", "wbs", "status"))
    fields = ("name", "employee", "wbs", "check_in", "check_out", "check_in_time",
              "check_out_time", "hours", "in_checkin_ref", "out_checkin_ref", "post_status")
    def value(row, key):
        raw = row.get(key)
        if key == "hours":
            return float(raw or 0)
        if raw and key in ("check_in", "check_out"):
            return attendance_datetime(raw, None, None).isoformat()
        if raw is not None and raw != "" and key in ("check_in_time", "check_out_time"):
            return attendance_datetime(None, raw, "2000-01-01").isoformat()
        return str(raw or "")
    return header, tuple(tuple(value(row, key) for key in fields) for row in sheet.employee)


class SupervisorAttendanceSheet(Document):
    def on_trash(self):
        if self.status == "Posted" or any(row.in_checkin_ref or row.out_checkin_ref for row in self.employee):
            frappe.throw(_("Posted or partially posted attendance cannot be deleted. Review corrections with HR."))

    def validate(self):
        old = self.get_doc_before_save()
        if old and old.status == "Posted":
            if _signature(old) != _signature(self):
                frappe.throw(_("Posted attendance cannot be changed. Review corrections with HR."))
            return
        if self.status == "Posted" and not self.flags.get("attendance_posting"):
            frappe.throw(_("Use Post Attendance to mark a sheet as Posted."))
        if not self.project or not self.sheet_date:
            frappe.throw(_("Select Project and Sheet Date before saving attendance."))
        validate_attendance_wbs(self)
        periods = []
        for row in self.employee:
            if not row.employee:
                if row.check_in or row.check_out or row.check_in_time or row.check_out_time:
                    frappe.throw(_("Row {0}: select Employee before entering times.").format(row.idx))
                continue
            try:
                period = attendance_period(row, self.sheet_date)
            except ValueError as error:
                frappe.throw(_("Row {0}: {1}").format(row.idx, str(error)))
            if not period:
                row.hours = 0
                continue
            start, end = period
            row.check_in, row.check_out = start, end
            row.hours = round((end-start).total_seconds()/3600, 2) if end else 0
            for previous, other_period in periods:
                if previous.employee == row.employee and periods_overlap(period, other_period):
                    frappe.throw(_("Rows {0} and {1}: this employee has overlapping working hours.").format(previous.idx, row.idx))
            periods.append((row, period))
        validate_other_sheets(self, periods)


def validate_attendance_wbs(sheet):
    names = {row.wbs for row in sheet.employee if row.wbs} | ({sheet.wbs} if sheet.wbs else set())
    for name in sorted(names):
        wbs = frappe.db.get_value("WBS", name, ["project", "is_manpower", "is_group", "disabled"], as_dict=True)
        if not wbs or wbs.project != sheet.project or not cint(wbs.is_manpower) or cint(wbs.disabled):
            frappe.throw(_("Attendance WBS must be an active Manpower WBS belonging to the selected Project."))


def validate_other_sheets(sheet, periods):
    employees = sorted({row.employee for row, _ in periods})
    if not employees:
        return
    # Serialize each employee until commit/rollback, always in the same order.
    frappe.db.sql("SELECT name FROM `tabEmployee` WHERE name IN %(employees)s ORDER BY name FOR UPDATE",
                  {"employees": tuple(employees)})
    # Current read sees concurrent commits under MariaDB REPEATABLE READ.
    # Lock child rows only; other saves may already hold their own header lock.
    existing = frappe.db.sql("""
        SELECT name,parent,employee,check_in,check_out,check_in_time,check_out_time
        FROM `tabSupervisor Attendance Line`
        WHERE employee IN %(employees)s AND parent != %(sheet)s
          AND parenttype='Supervisor Attendance Sheet' AND parentfield='employee'
          AND docstatus < 2
        ORDER BY employee,name FOR UPDATE
    """, {"employees": tuple(employees), "sheet": sheet.name or ""}, as_dict=True)
    dates = {}
    for saved in existing:
        if saved.parent not in dates:
            dates[saved.parent] = frappe.db.get_value("Supervisor Attendance Sheet", saved.parent, "sheet_date")
        try:
            other = attendance_period(saved, dates[saved.parent])
        except ValueError:
            frappe.throw(_("An existing attendance period needs correction before this employee can be recorded again."))
        if other:
            for row, period in periods:
                if row.employee == saved.employee and periods_overlap(period, other):
                    frappe.throw(_("Row {0}: this employee already has overlapping working hours on another attendance sheet.").format(row.idx))


@frappe.whitelist()
def get_supervisor_team(supervisor=None, sheet_date=None):
    if not frappe.has_permission("Supervisor Attendance Sheet", "read"):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    if not supervisor or not sheet_date:
        return []
    return frappe.db.sql("""
        SELECT DISTINCT employee FROM `tabSupervisor WBS Assignment`
        WHERE supervisor=%(supervisor)s AND active=1 AND from_date<=%(day)s
          AND (to_date IS NULL OR to_date='' OR to_date>=%(day)s)
        ORDER BY employee
    """, {"supervisor": supervisor, "day": getdate(sheet_date)}, pluck="employee")


@frappe.whitelist(methods=["POST"])
def post_supervisor_attendance(sheet_name):
    if not sheet_name:
        frappe.throw(_("Attendance sheet is required."))
    frappe.db.sql("SELECT name FROM `tabSupervisor Attendance Sheet` WHERE name=%s FOR UPDATE", sheet_name)
    sheet = frappe.get_doc("Supervisor Attendance Sheet", sheet_name)
    sheet.check_permission("write")
    if sheet.status == "Posted":
        return {"ok": True, "posted_rows": 0, "skipped_rows": 0, "error_rows": 0, "msg": _("Already posted")}
    sheet.validate()
    rows = [row for row in sheet.employee if row.employee]
    if not rows:
        frappe.throw(_("Add employee attendance before posting."))
    # Validate the entire batch before inserting. Exceptions roll it all back.
    for row in rows:
        if not row.wbs or not row.check_in or not row.check_out:
            frappe.throw(_("Row {0}: WBS, Check In and Check Out are required before posting.").format(row.idx))
        if row.in_checkin_ref or row.out_checkin_ref:
            frappe.throw(_("Partially posted legacy attendance needs HR review before retrying."))
        for stamp, kind in ((row.check_in, "IN"), (row.check_out, "OUT")):
            if frappe.db.exists("Employee Checkin", {"employee": row.employee, "time": stamp, "log_type": kind}):
                frappe.throw(_("Row {0}: an Employee Checkin already exists for this time and direction.").format(row.idx))
    for row in rows:
        for field, stamp, kind in (("in_checkin_ref", row.check_in, "IN"), ("out_checkin_ref", row.check_out, "OUT")):
            punch = frappe.get_doc({"doctype": "Employee Checkin", "employee": row.employee, "time": stamp, "log_type": kind})
            punch.insert()
            row.set(field, punch.name)
        row.post_status, row.error_message = "Posted", ""
    sheet.status, sheet.posted_on, sheet.posted_by = "Posted", nowdate(), frappe.session.user
    sheet.flags.attendance_posting = True
    sheet.save()
    return {"ok": True, "posted_rows": len(rows), "skipped_rows": 0, "error_rows": 0}
