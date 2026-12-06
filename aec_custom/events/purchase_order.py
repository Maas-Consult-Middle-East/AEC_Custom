"""Project isolation for both legacy and fixture-created WBS links."""
import frappe
from frappe import _


def validate_wbs_project(doc, method=None):
    links = [(doc.get(field), doc.get("project")) for field in ("wbs", "custom_wbs")]
    for row in doc.items:
        links.extend((row.get(field), row.get("project") or doc.get("project"))
                     for field in ("wbs", "custom_wbs"))
    for name, project in links:
        if name and (not project or frappe.db.get_value("WBS", name, "project") != project):
            frappe.throw(_("Select a WBS belonging to the Purchase Order or item Project."))
