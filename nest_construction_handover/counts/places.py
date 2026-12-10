"""Where a stock count happens, and the freeze on those warehouses.

A count covers one warehouse, or a whole van (the van group and every
compartment under it). From release until close-off or cancel, no stock may
move in or out of those warehouses, so the snapshot stays true.
"""

import frappe
from frappe import _

COUNT = "Stock Count"
OPEN = ("Counting", "Submitted", "Recount")

# Fields that name a warehouse on stock documents and their rows.
HEAD_FIELDS = ("set_warehouse", "from_warehouse", "to_warehouse", "set_target_warehouse")
ROW_FIELDS = ("warehouse", "s_warehouse", "t_warehouse", "from_warehouse", "target_warehouse", "rejected_warehouse")
# These move stock only when "Update Stock" is ticked.
UPDATE_STOCK_DOCTYPES = ("Sales Invoice", "Purchase Invoice")


def check_count_warehouse(warehouse):
	"""Refuse a group that is not a van, and a single van compartment."""
	w = frappe.db.get_value("Warehouse", warehouse, ["is_group", "handover_role", "parent_warehouse"], as_dict=True)
	if not w:
		frappe.throw(_("Warehouse {0} does not exist.").format(warehouse))
	if w.is_group and w.handover_role != "Van":
		frappe.throw(_("{0} is a group. Count one warehouse in it, or a van.").format(warehouse))
	if not w.is_group and is_van(w.parent_warehouse):
		frappe.throw(_("{0} is part of a van. Count the whole van ({1}).").format(warehouse, w.parent_warehouse))


def stock_warehouses(warehouse):
	"""The warehouses stock sits in: a van's compartments, or the warehouse itself."""
	lft, rgt, is_group = frappe.db.get_value("Warehouse", warehouse, ["lft", "rgt", "is_group"])
	if not is_group:
		return [warehouse]
	return frappe.get_all(
		"Warehouse", filters={"lft": [">", lft], "rgt": ["<", rgt], "is_group": 0}, pluck="name", order_by="lft"
	)


def compartment(warehouse):
	return frappe.db.get_value("Warehouse", warehouse, "van_category") or ""


def assigned_users(warehouse):
	"""Enabled users whose Assigned Warehouse is this warehouse (or, for a van, one of its parts)."""
	names = [warehouse] + (stock_warehouses(warehouse) if is_van(warehouse) else [])
	return frappe.get_all(
		"User", filters={"custom_assigned_warehouse": ["in", names], "enabled": 1}, pluck="name", order_by="name"
	)


def frozen_by(warehouse, ignore=None):
	"""The open count that freezes this warehouse, or None."""
	return frozen_map(ignore).get(warehouse)


def frozen_map(ignore=None):
	"""{warehouse: count name} for every warehouse under an open count."""
	frozen = {}
	for count in frappe.get_all(COUNT, filters={"status": ["in", OPEN]}, fields=["name", "warehouse"]):
		if count.name == ignore:
			continue
		for warehouse in [count.warehouse, *stock_warehouses(count.warehouse)]:
			frozen[warehouse] = count.name
	return frozen


def check_not_frozen(warehouses):
	"""Throw if any of these warehouses is being counted."""
	frozen = frozen_map()
	for warehouse in warehouses:
		if warehouse and warehouse in frozen:
			frappe.throw(
				_("{0} is being counted ({1}). Stock cannot move until the count is closed.").format(
					warehouse, frozen[warehouse]
				),
				title=_("Stock count in progress"),
			)


def block_frozen_stock(doc, method=None):
	"""doc_events hook: no stock document may touch a warehouse being counted.

	Lets through the Stock Reconciliation that close-off makes: its warehouse
	is still frozen until that same transaction marks the count Closed.
	"""
	if doc.doctype in UPDATE_STOCK_DOCTYPES and not doc.get("update_stock"):
		return
	if doc.doctype == "Stock Reconciliation" and frappe.flags.nch_closing_count:
		return
	check_not_frozen(_warehouses_on(doc))


def _warehouses_on(doc):
	found = {doc.get(field) for field in HEAD_FIELDS}
	for row in doc.get("items") or []:
		found.update(row.get(field) for field in ROW_FIELDS)
	found.discard(None)
	found.discard("")
	return found


def is_van(warehouse):
	if not warehouse:
		return False
	w = frappe.db.get_value("Warehouse", warehouse, ["is_group", "handover_role"], as_dict=True)
	return bool(w and w.is_group and w.handover_role == "Van")
