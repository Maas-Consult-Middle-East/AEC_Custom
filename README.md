# AEC Custom — WBS and site operations

**Draft user guide. Source reviewed: 6 December 2026.** This app was identified on the Contabo test site. Source preservation and repository publication do not establish production or Frappe Cloud readiness.

## Purpose

AEC Custom adds a **Work Breakdown Structure (WBS)** for organizing work and tracking budgets/releases. It also includes purchasing controls, supervisor assignments, attendance entry and item-naming changes.

## WBS workflow

1. Open **WBS** and create the hierarchy using parent records and **Is Group** where appropriate. Maintain the WBS number and name.
2. Set the **Budget** and **Release** values. The form checks that release does not exceed budget. Child numbers and the placement path are assisted by browser scripts.
3. Link applicable Purchase Orders and their items to WBS records. The purchasing script compares proposed commitments with released amounts and existing submitted Purchase Order commitments.
4. Use the WBS reports to review release/commitment balances. Reconcile the reports with the underlying transactions before relying on the totals.
5. For an approved budget adjustment, **Transfer Budget** moves an amount between WBS records and writes incoming/outgoing history. The browser presents this action to System Managers. Review the resulting balances and both history records.

**Is Completed (Technical Completion)** is represented by the WBS `disabled` field. Its effect on new purchasing selections needs a specific test.

## Supervisor and attendance workflow

**Supervisor WBS Assignment** links an employee to a supervisor for an active date range. Its server code rejects end dates before start dates and overlapping active assignments for the same employee. Despite the form's name, the captured schema does not contain a direct WBS selector.

**Supervisor Attendance Sheet** can fetch employees assigned to a supervisor on the selected date. Enter check-in/check-out times and review calculated hours. Its posting action creates **Employee Checkin** records; it is not merely saving a timesheet and does not itself certify payroll attendance or salary calculation. Duplicate-posting controls and permissions need testing.

## Other changes

- **Item naming:** builds the item name from the custom base name, Material and Item Type.
- **Supplier Quotation:** includes an Update Items dialog intended to change submitted quotation rows. Its source paths need repair/review before use.
- **Fixtures:** include custom fields, property setters and WBS report definitions. These are configuration definitions, not a backup of WBS records, employees or transactions.

The captured report fixtures contain **WBS**, **WBS Report 2A**, **WBS Report 2B**, **WBS Commitment Vs Release** and **WBS Release Balance**. Test-site metadata instead includes **Detailed WBS** among its WBS reports. This difference must be reconciled before claiming a fresh installation reproduces all configured reports.

## Requirements and review points

Packaging declares Python 3.10+ and Frappe 14–16. The features also use ERPNext procurement and HRMS Employee Checkin records. Compatibility on the target Cloud bench has not been tested.

- WBS budget/release checks and transfer orchestration are implemented in browser scripts. The WBS server controller inherits NestedSet without equivalent custom validation. Transfers save the two records in separate requests; server authorization, concurrency and failure recovery need review.
- The Supplier Quotation hook names a function absent from its captured module. That module contains request-time code at import scope. The dialog also calls a controller path absent from the captured files. Do not treat this feature as operationally verified.
- Attendance posting inserts check-in records with elevated permission handling. Verify who can call it and which employees they may manage.
- No WBS calculation, purchasing submission, budget transfer, attendance posting or ordinary-user permission test was executed during preservation.

Production and integration settings were left unchanged. Installing this app on the Cloud trial or enabling any integration is a separate migration step.

## Source and license

Preserved from `/home/frappe/frappe-bench/apps/aec_custom`, branch `main`, source commit `de3388ee233cef5872782560ea5672f6295542b7`. The capture contains 55 tracked files; individual file hashes were verified. Git history, site configuration, site files and database records were not captured for publication. A credential-pattern scan found no matches in these files; that is a limited scan, not a complete security audit.

Original project: **Custom Frappe app for AEC**. Author metadata: **Salman Adayatt / Maas Consult**. License: **MIT**; see `license.txt` in the repository. Original source and license attribution are retained.

Source entry points: `aec_custom/hooks.py`, `aec_custom/aec_custom/doctype/wbs/`, `supervisor_wbs_assignment/`, `supervisor_attendance_sheet/`, `aec_custom/public/js/`, `aec_custom/events/` and `aec_custom/fixtures/`.
