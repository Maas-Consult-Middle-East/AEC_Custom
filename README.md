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

## Attendance and project controls — proposed improvements

The feature branch adds a **Project** link and a **Manpower** checkbox to WBS. Checked means Manpower; unchecked means Material. Parent and child WBS must share a Project. Existing WBS are not automatically assigned to a Project or marked as Manpower.

On Supervisor Attendance Sheet, select **Project** first. Default WBS, employee-row WBS and the **Bulk WBS** dialog offer active Manpower WBS for that Project only. Bulk WBS asks for Project before WBS and updates the saved form values for all employee rows. Purchase Order header/item WBS links are also restricted to their selected Project, supporting both `wbs` and `custom_wbs` field names.

Server checks reject overlapping work periods for the same employee within a sheet or across other non-cancelled Supervisor Attendance Sheets, regardless of supervisor, WBS or Project. Back-to-back periods such as 08:00–12:00 and 12:00–16:00 are allowed. A check-in without a check-out occupies an open period until completed. Use full datetimes for overnight periods; time-only entries use Sheet Date.

Posting requires a complete IN/OUT pair and WBS on every employee row. The whole batch is checked before inserting punches, repeated posting is a no-op, and previously posted time/allocation fields cannot be changed. Normal Employee Checkin create permissions apply; no roles are automatically granted. Legacy partially posted records require HR review.

Portable tests cover interval and controller behavior plus client filters/bulk application. They do not replace a real Frappe/MariaDB migration, simultaneous-request, rollback and ordinary-role acceptance test. See [acceptance checklist](docs/wbs-controls-acceptance.md). These changes are prepared on an isolated feature branch; no live site has been updated.

## Requirements and review points

Packaging declares Python 3.10+ and Frappe 14–16. The features also use ERPNext procurement and HRMS Employee Checkin records. Compatibility on the target Cloud bench has not been tested.

- WBS project consistency and release-versus-budget checks now also run on the server. Budget transfers still save the two records in separate requests; transfer authorization, concurrency and failure recovery need separate review.
- The Supplier Quotation hook names a function absent from its captured module. That module contains request-time code at import scope. The dialog also calls a controller path absent from the captured files. Do not treat this feature as operationally verified.
- Attendance posting inserts check-in records with elevated permission handling. Verify who can call it and which employees they may manage.
- No WBS calculation, purchasing submission, budget transfer, attendance posting or ordinary-user permission test was executed during preservation.

Production and integration settings were left unchanged. Installing this app on the Cloud trial or enabling any integration is a separate migration step.

## Base source and license

Preserved from `/home/frappe/frappe-bench/apps/aec_custom`, branch `main`, source commit `de3388ee233cef5872782560ea5672f6295542b7`. The capture contains 55 tracked files; individual file hashes were verified. Git history, site configuration, site files and database records were not captured for publication. A credential-pattern scan found no matches in these files; that is a limited scan, not a complete security audit.

Original project: **Custom Frappe app for AEC**. Author metadata: **Salman Adayatt / Maas Consult**. License: **MIT**; see `license.txt` in the repository. Original source and license attribution are retained.

Source entry points: `aec_custom/hooks.py`, `aec_custom/aec_custom/doctype/wbs/`, `supervisor_wbs_assignment/`, `supervisor_attendance_sheet/`, `aec_custom/public/js/`, `aec_custom/events/` and `aec_custom/fixtures/`.
