import json

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import flt

from nest_construction_handover.counts import api, sheet
from nest_construction_handover.install import _stock_count_tile

COMPANY = "Com-struct South Africa"
ABBR = "CSA"
MANAGER = "sc-manager@example.com"
COUNTER = "sc-counter@example.com"
OTHER = "sc-other@example.com"
STORE = f"_Test SC Store - {ABBR}"
VAN = f"_Test SC VAN - {ABBR}"
ITEMS = ("_TSC-A", "_TSC-B", "_TSC-C")
# The tests make their own warehouses, items and users on the site's real company.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Warehouse", "Company", "User", "Stock Reconciliation", "Stock Count Reason", "Item", "Item Group", "UOM"]


class TestStockCount(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_user(MANAGER, ["Stock Manager", "Stock User"])
		_user(COUNTER, ["Stock User"], STORE)
		_user(OTHER, ["Stock User"])
		_warehouses()
		for code in ITEMS:
			_item(code)
		_receive(STORE, {"_TSC-A": 10, "_TSC-B": 5})
		_receive(f"_Test SC VAN Van Stock - {ABBR}", {"_TSC-A": 3})

	def tearDown(self):
		frappe.set_user("Administrator")
		# Each test starts clean: an open count from one test would freeze the next.
		frappe.db.rollback()

	# ---- release ------------------------------------------------------

	def test_release_snapshots_every_bin(self):
		count = _released(STORE)
		self.assertEqual(count.status, "Counting")
		self.assertEqual({r.item_code: r.system_qty for r in count.items}, {"_TSC-A": 10, "_TSC-B": 5})

	def test_van_count_covers_compartments(self):
		_user(COUNTER, ["Stock User"], VAN)
		count = _released(VAN)
		self.assertTrue(count.is_van)
		self.assertEqual([(r.compartment, r.item_code) for r in count.items], [("Van Stock", "_TSC-A")])

	def test_compartment_alone_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			_new_count(f"_Test SC VAN Assets - {ABBR}")

	def test_second_open_count_on_warehouse_is_refused(self):
		_released(STORE)
		with self.assertRaises(frappe.ValidationError):
			_released(STORE)

	def test_default_counter_is_assigned_user(self):
		frappe.set_user(MANAGER)
		self.assertEqual(api.default_counter(STORE), [COUNTER])

	# ---- freeze -------------------------------------------------------

	def test_frozen_warehouse_refuses_stock_entry(self):
		_released(STORE)
		with self.assertRaisesRegex(frappe.ValidationError, "being counted"):
			_receive(STORE, {"_TSC-A": 1})

	def test_frozen_warehouse_refuses_new_docket(self):
		_released(STORE)
		docket = frappe.get_doc({
			"doctype": "Stock Handover Docket", "docket_id": frappe.generate_hash(), "company": COMPANY,
			"from_warehouse": STORE, "to_warehouse": VAN, "given_by": "Administrator",
			"items": [{"item_code": "_TSC-A", "qty_sent": 1}],
		})
		with self.assertRaisesRegex(frappe.ValidationError, "being counted"):
			docket.insert(ignore_permissions=True)

	def test_open_docket_blocks_release(self):
		frappe.get_doc({
			"doctype": "Stock Handover Docket", "docket_id": frappe.generate_hash(), "company": COMPANY,
			"from_warehouse": STORE, "to_warehouse": VAN, "given_by": "Administrator",
			"items": [{"item_code": "_TSC-A", "qty_sent": 1}],
		}).insert(ignore_permissions=True)
		with self.assertRaisesRegex(frappe.ValidationError, "open handovers"):
			_released(STORE)

	def test_warehouse_query_offers_stores_and_whole_vans(self):
		frappe.set_user(MANAGER)
		found = [row[0] for row in api.warehouse_query("Warehouse", "_Test SC", "name", 0, 20)]
		self.assertEqual(sorted(found), [STORE, VAN])

	def test_cancel_lifts_freeze(self):
		count = _released(STORE)
		frappe.set_user(MANAGER)
		api.cancel(count.name, "Wrong day")
		frappe.set_user("Administrator")
		_receive(STORE, {"_TSC-A": 1})
		self.assertEqual(frappe.db.get_value("Stock Count", count.name, "status"), "Cancelled")

	# ---- counting -----------------------------------------------------

	def test_counter_never_sees_system_qty(self):
		count = _released(STORE)
		frappe.set_user(COUNTER)
		data = api.lines(count.name)
		self.assertEqual(len(data["lines"]), 2)
		for line in data["lines"]:
			self.assertNotIn("system_qty", line)
			self.assertNotIn("variance_qty", line)

	def test_other_user_cannot_count_or_read(self):
		count = _released(STORE)
		frappe.set_user(OTHER)
		with self.assertRaises(frappe.PermissionError):
			api.lines(count.name)
		self.assertFalse(frappe.has_permission("Stock Count", "read", count.name, user=OTHER))
		self.assertEqual(frappe.get_list("Stock Count", filters={"name": count.name}), [])

	def test_submit_refused_until_all_counted(self):
		count = _released(STORE)
		frappe.set_user(COUNTER)
		api.save_counts(count.name, json.dumps([{"line_id": _line(count, "_TSC-A").line_id, "qty": 10}]))
		with self.assertRaisesRegex(frappe.ValidationError, "not counted"):
			api.submit_count(count.name)

	def test_counter_can_add_found_item(self):
		count = _released(STORE)
		frappe.set_user(COUNTER)
		api.save_counts(count.name, [{"item_code": "_TSC-C", "qty": 2}])
		count.reload()
		self.assertEqual(_line(count, "_TSC-C").added_by_counter, 1)

	def test_bad_row_saves_nothing(self):
		count = _released(STORE)
		frappe.set_user(COUNTER)
		rows = [{"line_id": _line(count, "_TSC-A").line_id, "qty": 9}, {"line_id": "nope", "qty": 1}]
		with self.assertRaises(frappe.ValidationError):
			api.save_counts(count.name, rows)
		count.reload()
		self.assertFalse(_line(count, "_TSC-A").counted)

	# ---- review and close ---------------------------------------------

	def test_recount_shows_only_picked_lines_and_keeps_history(self):
		count = _counted(STORE, {"_TSC-A": 8, "_TSC-B": 5})
		frappe.set_user(MANAGER)
		api.request_recount(count.name, [_line(count, "_TSC-A").line_id])
		frappe.set_user(COUNTER)
		data = api.lines(count.name)
		self.assertEqual([line["item_code"] for line in data["lines"]], ["_TSC-A"])
		self.assertIsNone(data["lines"][0]["counted_qty"])
		api.save_counts(count.name, [{"line_id": data["lines"][0]["line_id"], "qty": 9}])
		api.submit_count(count.name)
		count.reload()
		self.assertEqual([(h.round, h.counted_qty) for h in count.history if h.item_code == "_TSC-A"], [(1, 8), (2, 9)])

	def test_close_needs_decision_and_reason(self):
		count = _counted(STORE, {"_TSC-A": 8, "_TSC-B": 5})
		frappe.set_user(MANAGER)
		with self.assertRaisesRegex(frappe.ValidationError, "reason"):
			api.close_off(count.name)

	def test_counts_cannot_be_edited_in_form(self):
		count = _counted(STORE, {"_TSC-A": 8, "_TSC-B": 5})
		frappe.set_user(MANAGER)
		count = frappe.get_doc("Stock Count", count.name)
		_line(count, "_TSC-A").counted_qty = 10
		with self.assertRaisesRegex(frappe.ValidationError, "cannot be edited"):
			count.save()

	def test_close_makes_draft_reconciliation_of_adjusted_lines(self):
		count = _counted(STORE, {"_TSC-A": 8, "_TSC-B": 4})
		frappe.set_user(MANAGER)
		count = frappe.get_doc("Stock Count", count.name)
		_decide(_line(count, "_TSC-A"), "Adjust to count", "Damaged")
		_decide(_line(count, "_TSC-B"), "Keep system qty", "Count Error (Keep System)")
		count.save()
		sr_name = api.close_off(count.name)
		sr = frappe.get_doc("Stock Reconciliation", sr_name)
		self.assertEqual(sr.docstatus, 0)
		self.assertEqual(sr.purpose, "Stock Reconciliation")
		self.assertEqual(sr.stock_count, count.name)
		self.assertEqual([(r.item_code, flt(r.qty), r.stock_count_reason) for r in sr.items], [("_TSC-A", 8, "Damaged")])
		self.assertEqual(frappe.db.get_value("Stock Count", count.name, "status"), "Closed")
		frappe.set_user("Administrator")
		_receive(STORE, {"_TSC-A": 1})  # unfrozen

	def test_variance_report_for_manager_only(self):
		from nest_construction_handover.construction_handover.report.stock_count_variance.stock_count_variance import execute

		count = _counted(STORE, {"_TSC-A": 8, "_TSC-B": 5})
		frappe.set_user(MANAGER)
		_columns, rows, _msg, _chart, summary = execute({"stock_count": count.name, "only_variances": 1})
		self.assertEqual([(r["item_code"], r["variance_qty"], r["variance_value"]) for r in rows], [("_TSC-A", -2, -200)])
		self.assertEqual(summary[1]["value"], 1)
		frappe.set_user(COUNTER)
		with self.assertRaises(frappe.PermissionError):
			execute({"stock_count": count.name})

	# ---- Excel --------------------------------------------------------

	def test_excel_round_trip(self):
		count = _released(STORE)
		frappe.set_user(COUNTER)
		content = sheet.build_sheet(count)
		filled = _fill_sheet(content, {"_TSC-A": 7, "_TSC-B": 5})
		f = frappe.get_doc({"doctype": "File", "file_name": "count.xlsx", "content": filled, "is_private": 1}).insert(ignore_permissions=True)
		api.upload_sheet(count.name, f.file_url)
		self.assertFalse(frappe.db.exists("File", f.name))  # read, then deleted
		count.reload()
		self.assertEqual({r.item_code: (r.counted, r.counted_qty, r.count_source) for r in count.items}, {"_TSC-A": (1, 7, "Excel"), "_TSC-B": (1, 5, "Excel")})

	# ---- home tile ------------------------------------------------------

	def test_stock_manager_home_gets_new_count_tile(self):
		if not frappe.db.exists("DocType", "Nest Home Tile"):
			self.skipTest("nest_home is not installed")
		frappe.db.delete("Nest Home Layout Tile", {"tile": "NCH-TILE-STOCK-COUNT"})
		frappe.db.delete("Nest Home Tile", {"name": "NCH-TILE-STOCK-COUNT"})
		layout = frappe.get_doc({"doctype": "Nest Home Layout", "layout_name": "_Test SC Home", "applies_to": "Role", "role": "Stock Manager"}).insert(ignore_permissions=True)
		_stock_count_tile()
		self.assertEqual(frappe.db.get_value("Nest Home Tile", "NCH-TILE-STOCK-COUNT", "route"), "/app/stock-count/new")
		self.assertEqual([r.tile for r in layout.reload().tiles], ["NCH-TILE-STOCK-COUNT"])
		_stock_count_tile()  # made once
		self.assertEqual(len(layout.reload().tiles), 1)


	def test_tile_badges_count_open_counts_per_status(self):
		before = _tile_values()
		_new_count(STORE)
		_released(VAN)
		frappe.set_user(MANAGER)
		after = _tile_values()
		self.assertEqual(after["Draft"] - before["Draft"], 1)
		self.assertEqual(after["Counting"] - before["Counting"], 1)
		self.assertEqual(list(after), ["Draft", "Counting", "Recount", "Submitted"])
		frappe.set_user(COUNTER)
		self.assertEqual(api.tile_counts(), 0)  # no badges for a counter

# ---- fixtures -----------------------------------------------------------------


def _new_count(warehouse, counter=COUNTER):
	frappe.set_user(MANAGER)
	count = frappe.get_doc({"doctype": "Stock Count", "warehouse": warehouse, "counter": counter}).insert()
	frappe.set_user("Administrator")
	return count


def _released(warehouse):
	count = _new_count(warehouse)
	frappe.set_user(MANAGER)
	api.release(count.name)
	frappe.set_user("Administrator")
	return frappe.get_doc("Stock Count", count.name)


def _counted(warehouse, qtys):
	count = _released(warehouse)
	frappe.set_user(COUNTER)
	api.save_counts(count.name, [{"line_id": _line(count, code).line_id, "qty": qty} for code, qty in qtys.items()])
	api.submit_count(count.name)
	frappe.set_user("Administrator")
	return frappe.get_doc("Stock Count", count.name)


def _line(count, item_code):
	return next(r for r in count.items if r.item_code == item_code)


def _decide(line, decision, reason):
	line.decision, line.reason = decision, reason


def _fill_sheet(content, qtys):
	from io import BytesIO

	from openpyxl import load_workbook

	wb = load_workbook(BytesIO(content))
	ws = wb.active
	for row in ws.iter_rows(min_row=sheet.FIRST_ROW):
		if row[2].value in qtys:
			row[sheet.QTY_COL - 1].value = qtys[row[2].value]
	out = BytesIO()
	wb.save(out)
	return out.getvalue()


def _user(email, roles, warehouse=None):
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": email.split("@")[0], "send_welcome_email": 0}).insert(ignore_permissions=True)
	user = frappe.get_doc("User", email)
	user.add_roles(*roles)
	frappe.db.set_value("User", email, "custom_assigned_warehouse", warehouse)


def _warehouses():
	_warehouse("_Test SC Store", is_group=0)
	_warehouse("_Test SC VAN", is_group=1, handover_role="Van")
	for category in ("Goods In Transit", "Technician Tools", "Assets", "Van Stock"):
		_warehouse(f"_Test SC VAN {category}", parent=VAN, handover_role="Van", van_category=category)


def _warehouse(name, parent=None, **kw):
	if frappe.db.exists("Warehouse", f"{name} - {ABBR}"):
		return
	frappe.get_doc({
		"doctype": "Warehouse", "warehouse_name": name, "company": COMPANY,
		"parent_warehouse": parent or f"All Warehouses - {ABBR}", **kw,
	}).insert(ignore_permissions=True)


def _item(code):
	if not frappe.db.exists("Item", code):
		frappe.get_doc({
			"doctype": "Item", "item_code": code, "item_name": code, "item_group": "All Item Groups",
			"stock_uom": "Nos", "is_stock_item": 1, "valuation_rate": 100,
		}).insert(ignore_permissions=True)


def _receive(warehouse, qtys):
	se = frappe.get_doc({
		"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "company": COMPANY,
		"items": [{"item_code": code, "qty": qty, "t_warehouse": warehouse, "basic_rate": 100} for code, qty in qtys.items()],
	})
	se.insert(ignore_permissions=True)
	se.submit()


def _tile_values():
	frappe.set_user(MANAGER)
	values = {c["title"]: c["value"] for c in api.tile_counts()["counts"]}
	frappe.set_user("Administrator")
	return values
