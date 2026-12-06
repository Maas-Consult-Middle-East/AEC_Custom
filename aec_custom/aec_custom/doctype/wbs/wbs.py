# Copyright (c) 2026, Salman Adayatt and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils.nestedset import NestedSet

class WBS(NestedSet):
    def validate(self):
        if self.parent_wbs:
            parent = frappe.db.get_value("WBS", self.parent_wbs, ["project", "is_group"], as_dict=True)
            if not parent or not parent.project or not parent.is_group:
                frappe.throw(_("Select a parent group WBS with a Project."))
            if not self.project:
                self.project = parent.project
            if self.project != parent.project:
                frappe.throw(_("Parent and child WBS must belong to the same Project."))
        if not self.project:
            frappe.throw(_("Select a Project for this WBS."))
        if self.release and self.release > (self.budget or 0):
            frappe.throw(_("Release cannot exceed Budget."))
        children = frappe.get_all("WBS", filters={"parent_wbs": self.name}, fields=["project"])
        if any(child.project and child.project != self.project for child in children):
            frappe.throw(_("This Project conflicts with existing child WBS records."))
