"""Custom fields this app needs on standard doctypes.

Kept in code rather than as fixtures so a fresh install on the next tenant
brings them along without anyone remembering to export anything. Run on
install and on every migrate, so a field added here reaches sites that
already have the app.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

CUSTOM_FIELDS = {
	"Warehouse": [
		{
			"fieldname": "handover_role",
			"label": "Handover Role",
			"fieldtype": "Select",
			"options": "\nMain Store\nVan\nSite Store",
			"insert_after": "warehouse_type",
			"description": (
				"Where this warehouse sits in the handover chain. Drives who may "
				"hand stock to whom. Leave blank for warehouses not used in the field."
			),
		},
		{
			"fieldname": "van_category",
			"label": "Van Category",
			"fieldtype": "Select",
			"options": "\nGoods In Transit\nTechnician Tools\nAssets\nVan Stock",
			"insert_after": "handover_role",
			"depends_on": "eval:doc.handover_role=='Van' && !doc.is_group",
			"description": "Which of the van's four warehouses this is.",
		},
	],
	"User": [
		{
			"fieldname": "custom_handover_pin",
			"label": "Handover PIN",
			"fieldtype": "Password",
			"insert_after": "username",
			"description": (
				"Four digits, used to sign stock handover dockets. This is a "
				"signature, not a login credential."
			),
		},
		{
			"fieldname": "custom_assigned_warehouse",
			"label": "Assigned Warehouse",
			"fieldtype": "Link",
			"options": "Warehouse",
			"insert_after": "bio",
			"description": (
				"The store, van or site this user works from on the Van & Site Stock screen. "
				"For a van, the van itself (the group), not one of its compartments."
			),
		},
	],
	"Material Request": [
		{
			"fieldname": "custom_site_kit",
			"label": "Site Kit",
			"fieldtype": "Link",
			"options": "Site Kit",
			"insert_after": "set_warehouse",
			"read_only": 1,
			"description": (
				"The kit this booking was filled from on Book stock to a project. "
				"Issue to Van asks how many of its kits go on each van."
			),
		},
	],
}


STOCK_COUNT_FIELDS = {
	"Stock Reconciliation": [
		{
			"fieldname": "stock_count",
			"label": "Stock Count",
			"fieldtype": "Link",
			"options": "Stock Count",
			"insert_after": "purpose",
			"read_only": 1,
			"no_copy": 1,
			"description": "The stock count this reconciliation was made from at close-off.",
		},
	],
	"Stock Reconciliation Item": [
		{
			"fieldname": "stock_count_reason",
			"label": "Stock Count Reason",
			"fieldtype": "Link",
			"options": "Stock Count Reason",
			"insert_after": "qty",
			"read_only": 1,
			"no_copy": 1,
		},
		{
			"fieldname": "stock_count_note",
			"label": "Stock Count Note",
			"fieldtype": "Small Text",
			"insert_after": "stock_count_reason",
			"read_only": 1,
			"no_copy": 1,
		},
	],
}

# Made once; the Stock Manager keeps the list after that.
STOCK_COUNT_REASONS = (
	("Damaged", "Stock found damaged and written off."),
	("Theft / Loss", "Stock missing with no booking error found."),
	("Booking Error", "A movement was booked wrong or not at all."),
	("Found Stock", "Stock on the shelf that the system did not have."),
	("Expired / Obsolete", "Stock that can no longer be used."),
	("Count Error (Keep System)", "The count was wrong; the system quantity stands."),
)


def after_install():
	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True)
	create_custom_fields(STOCK_COUNT_FIELDS, ignore_validate=True)
	_stock_count_reasons()
	_stock_count_tile()
	frappe.db.commit()


def _stock_count_reasons():
	for reason, description in STOCK_COUNT_REASONS:
		if not frappe.db.exists("Stock Count Reason", reason):
			frappe.get_doc({"doctype": "Stock Count Reason", "reason": reason, "description": description}).insert(
				ignore_permissions=True
			)


TILE_NAME = "NCH-TILE-STOCK-COUNT"
STOCK_COUNT_TILE = {
	"label": "Stock Count",
	"route": "/app/stock-count/new",
	"icon": "ph-duotone ph-list-numbers",
	"color": "#46B838",
	"description": "Count a store or a van",
	"placement": "Tile",
	"count_method": "nest_construction_handover.counts.api.tile_counts",
}


def _stock_count_tile():
	"""Home tile for Stock Managers. Made once, so an admin who moves or removes it keeps that."""
	if not frappe.db.exists("DocType", "Nest Home Tile"):
		return
	if frappe.db.exists("Nest Home Tile", TILE_NAME):
		# Badges came after the tile: give them to a tile made before, unless an admin set another.
		if not frappe.db.get_value("Nest Home Tile", TILE_NAME, "count_method"):
			frappe.db.set_value("Nest Home Tile", TILE_NAME, "count_method", STOCK_COUNT_TILE["count_method"])
		# Renamed: an admin who chose another label keeps it.
		if frappe.db.get_value("Nest Home Tile", TILE_NAME, "label") == "New Stock Count":
			frappe.db.set_value("Nest Home Tile", TILE_NAME, "label", STOCK_COUNT_TILE["label"])
		return
	tile = frappe.get_doc({"doctype": "Nest Home Tile", "enabled": 1, **STOCK_COUNT_TILE})
	# A fixed name: the tile series counter lags names imported with fixtures, so it collides.
	tile.name = TILE_NAME
	tile.flags.name_set = True
	tile.insert(ignore_permissions=True)
	for name in frappe.get_all("Nest Home Layout", filters={"role": "Stock Manager"}, pluck="name"):
		layout = frappe.get_doc("Nest Home Layout", name)
		layout.append("tiles", {"tile": tile.name})
		layout.save(ignore_permissions=True)
