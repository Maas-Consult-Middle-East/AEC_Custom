# WBS controls: staging acceptance

Run these checks on an isolated staging copy with integrations disabled. Do not run them on production. This branch has not been deployed to Contabo test or Frappe Cloud.

## Setup and migration

1. Preserve a staging backup and the prior app commit. Keep email, scheduler, webhooks, scripts and external integrations disabled throughout testing.
2. Install/migrate the feature branch using the normal staging process. Confirm WBS has Project (Link to Project) and Manpower (Check, default 0), and the attendance sheet has Project and Default WBS. Existing source schemas had no project custom-field definitions in the read-only inventory.
3. Confirm no existing WBS budgets, releases, dates, check-in references or checkbox classifications were rewritten. Existing WBS begin unchecked; an authorized user must deliberately classify the relevant records and assign Projects before new attendance uses them.
4. Create two disposable Projects, each with group/child WBS records. Mark selected records Manpower and leave others unchecked for Material. Include a completed WBS. No real employee pay or tax transaction is needed.

## Project and type selection

- Before Project selection, attendance and Purchase Order WBS selectors offer no unrestricted results.
- WBS parent choices are active groups in the selected Project. An API save linking parent and child across Projects is rejected.
- Attendance Default WBS and employee-row choices contain only active, checked Manpower WBS from that Project. Material and completed WBS are absent; checked group WBS are allowed.
- Bulk WBS asks for Project and then WBS. Changing the dialog Project clears its prior WBS selection. Applying persists Project and WBS on every row after save/reload.
- Changing a sheet Project clears incompatible WBS links, and a forged/API save with Material or another Project's WBS is rejected.
- Purchase Order header links use the header Project; item links use item Project or header Project as fallback. Test both existing `wbs` and fixture `custom_wbs` field names where present.

## Attendance periods and posting

- Same employee, 08:00–12:00 plus 11:00–15:00: reject within one sheet and across separate sheets, supervisors, Projects and WBS records.
- Same employee, 08:00–12:00 plus 12:00–16:00: accept. Different employees may work the same hours.
- Exact duplicate, contained period and partially overlapping period: reject. A period ending exactly when another begins is allowed.
- Check-in without check-out: save as an open period; reject overlapping later work until completed. Posting requires both times. Check-out without check-in and zero/reversed duration: reject.
- Full datetimes 22:00 one day through 06:00 the next: reject an intersecting next-day period, accept an adjacent one.
- Two simultaneous saves for the same employee: at most one overlapping sheet commits. Exercise against the actual target MariaDB isolation level; the portable mocks do not prove lock behavior.
- Post a complete sheet: create one IN and one OUT per employee row. Verify hours and links. Post again: no new check-ins.
- Missing WBS/out time, existing matching punch, insufficient Employee Checkin create permission or failure on the second punch: reject with no committed partial batch. Force a failure to prove transaction rollback on the real site.
- Existing posted records remain readable; changing their employee, period, Project, WBS or generated references is rejected. Equivalent database Time/Datetime representations do not falsely mark a record changed.
- Deleting a posted/linked-punch sheet is blocked so its interval cannot disappear from duplicate checks while the punches remain.
- Review any legacy partially posted sheet with HR rather than silently reusing or deleting its punches.

## Scope and rollback

The overlap rule covers Supervisor Attendance Sheet periods and exact matching Employee Checkin punches at posting. It does not reconstruct arbitrary device/manual check-in sessions into working intervals or replace HRMS shift/attendance rules.

No new role grants, API keys, integration enablement or production deployment are included. Supplier Quotation hook/controller issues and atomic budget-transfer handling remain separate work.

Before rollback, preserve any staging records created with these fields. Restore the staging backup and prior code together if necessary; do not drop data columns or reassign historical WBS records to make an old version start.
