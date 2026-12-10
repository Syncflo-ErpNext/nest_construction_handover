"""The lines of a stock count: built from the Bins, then filled in by the counter."""

import frappe
from frappe import _
from frappe.utils import flt

from nest_construction_handover.counts import places


class CountLines:
	def __init__(self, count):
		self.count = count

	def fill_from_bins(self, lock=False):
		"""Every Bin in the warehouse (zero and negative too) becomes a line.

		lock=True takes a row lock on the Bins, so the snapshot cannot change
		under the release.
		"""
		warehouses = places.stock_warehouses(self.count.warehouse)
		Bin = frappe.qb.DocType("Bin")
		query = (
			frappe.qb.from_(Bin)
			.select(Bin.item_code, Bin.warehouse, Bin.actual_qty, Bin.valuation_rate)
			.where(Bin.warehouse.isin(warehouses))
			.orderby(Bin.warehouse)
			.orderby(Bin.item_code)
		)
		bins = (query.for_update() if lock else query).run(as_dict=True)
		items = _countable({b.item_code for b in bins})
		self.count.items = []
		for b in bins:
			if b.item_code in items:
				self.add(b.item_code, b.warehouse, b.actual_qty, b.valuation_rate)

	def add(self, item_code, warehouse, system_qty, valuation_rate, added=False):
		return self.count.append("items", {
			"line_id": frappe.generate_hash(length=8),
			"item_code": item_code,
			"warehouse": warehouse,
			"compartment": places.compartment(warehouse) if self.count.is_van else "",
			"system_qty": flt(system_qty),
			"valuation_rate": flt(valuation_rate) or flt(frappe.db.get_value("Item", item_code, "valuation_rate")),
			"added_by_counter": 1 if added else 0,
			"recount": 1 if added and self.count.status == "Recount" else 0,
		})

	def apply(self, rows):
		"""Save counts. rows: [{line_id, qty}] or, for an item not listed,
		[{item_code, warehouse, qty}]. qty blank clears a count. All or nothing."""
		plan, errors = self.plan(rows)
		if errors:
			frappe.throw("<br>".join(errors), title=_("Nothing was saved"))
		for target, qty, source in plan:
			line = target if not isinstance(target, tuple) else self.add(*target, added=True)
			line.counted = 0 if qty is None else 1
			line.counted_qty = qty
			line.count_source = source
		return len(plan)

	def plan(self, rows):
		by_id = {row.line_id: row for row in self.count.items}
		by_item = {(row.item_code, row.warehouse): row for row in self.count.items}
		in_round = {row.line_id for row in self.count.round_lines()}
		plan, errors, seen = [], [], set()
		for i, raw in enumerate(rows, 1):
			label = _("Row {0}").format(raw.get("row") or i)
			try:
				qty = _qty(raw.get("qty"))
				target = self.target(raw, by_id, by_item, in_round)
			except frappe.ValidationError as e:
				errors.append(f"{label}: {e}")
				continue
			key = target[:2] if isinstance(target, tuple) else target.line_id
			if key in seen:
				errors.append(_("{0}: this line is on the sheet twice.").format(label))
				continue
			seen.add(key)
			plan.append((target, qty, raw.get("source") or "Phone"))
		return plan, errors

	def target(self, raw, by_id, by_item, in_round):
		"""The line a row counts, or (item_code, warehouse, system_qty, rate) for a new line."""
		if raw.get("line_id"):
			line = by_id.get(raw["line_id"])
			if not line:
				raise frappe.ValidationError(_("unknown line {0}").format(raw["line_id"]))
			if line.line_id not in in_round:
				raise frappe.ValidationError(_("{0} is not in this recount").format(line.item_code))
			return line
		item_code = (raw.get("item_code") or "").strip()
		if not item_code:
			raise frappe.ValidationError(_("no line ID and no item code"))
		warehouse = self.warehouse_for(raw.get("warehouse"))
		line = by_item.get((item_code, warehouse))
		if line:
			if line.line_id not in in_round:
				raise frappe.ValidationError(_("{0} is not in this recount").format(item_code))
			return line
		_check_new_item(item_code)
		qty, rate = frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, ["actual_qty", "valuation_rate"]) or (0, 0)
		return (item_code, warehouse, qty, rate)

	def warehouse_for(self, given):
		"""A van line names its compartment, by warehouse or by category name."""
		if not self.count.is_van:
			return self.count.warehouse
		parts = {w: places.compartment(w) for w in places.stock_warehouses(self.count.warehouse)}
		for warehouse, category in parts.items():
			if given and given in (warehouse, category):
				return warehouse
		raise frappe.ValidationError(_("pick the compartment ({0})").format(", ".join(c for c in parts.values() if c)))


def _qty(value):
	if value is None or (isinstance(value, str) and not value.strip()):
		return None
	try:
		qty = float(value)
	except (TypeError, ValueError):
		raise frappe.ValidationError(_("quantity {0} is not a number").format(value)) from None
	if qty < 0:
		raise frappe.ValidationError(_("quantity cannot be below 0"))
	return qty


def _countable(item_codes):
	"""Enabled stock items. Serial and batch items are left off, as on the phone screen."""
	if not item_codes:
		return set()
	return set(frappe.get_all(
		"Item",
		filters={"name": ["in", list(item_codes)], "disabled": 0, "is_stock_item": 1, "has_serial_no": 0, "has_batch_no": 0},
		pluck="name",
	))


def _check_new_item(item_code):
	if not _countable({item_code}):
		raise frappe.ValidationError(_("{0} is not an enabled stock item, or is serial / batch tracked").format(item_code))
