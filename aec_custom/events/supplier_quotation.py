import frappe


def update_supplier_quotation_items(doc, method=None):
   
    if not doc:
        frappe.throw("Supplier Quotation document is missing")

    if doc.doctype != "Supplier Quotation":
        frappe.throw("This function can only be used for Supplier Quotation")

    items = doc.get("items") or []

    if not items:
        return

    for row in items:

        if not row.item_code:
            continue

        if not frappe.db.exists("Item", row.item_code):
            frappe.throw(
                "Item does not exist: " + str(row.item_code)
            )

        item_doc = frappe.get_doc("Item", row.item_code)

        row.item_name = row.item_name or item_doc.item_name

    
        row.description = (
            row.description
            or item_doc.description
            or item_doc.item_name
        )

        row.stock_uom = item_doc.stock_uom

        if not row.uom:
            row.uom = item_doc.stock_uom
        if not row.conversion_factor:
            row.conversion_factor = 1

        qty = row.qty or 0
        rate = row.rate or 0

        row.amount = qty * rate

    
    doc.flags.ignore_validate_update_after_submit = True

    for row in doc.get("items") or []:
        row.flags.ignore_validate_update_after_submit = True

  
    doc.run_method("calculate_taxes_and_totals")