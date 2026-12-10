"""Stock Count Variance: system qty against the count, line by line, with value."""

import frappe
from frappe import _
from frappe.utils import flt

EPSILON = 1e-9


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.stock_count:
		return _columns(), []
	count = frappe.get_doc("Stock Count", filters.stock_count)
	count.check_permission("read")
	if not count.has_permlevel_access_to("variance_value"):
		frappe.throw(_("Only a Stock Manager can see variances."), frappe.PermissionError)
	rounds = _rounds(count)
	rows = [_row(line, rounds.get(line.line_id, [])) for line in count.items]
	if filters.only_variances:
		rows = [r for r in rows if abs(r["variance_qty"]) > EPSILON or not r["counted"]]
	rows.sort(key=lambda r: abs(r["variance_value"]), reverse=True)
	return _columns(), rows, None, None, _summary(count)


def _row(line, counts):
	return {
		"compartment": line.compartment or line.warehouse,
		"item_code": line.item_code,
		"item_name": line.item_name,
		"item_group": line.item_group,
		"stock_uom": line.stock_uom,
		"system_qty": flt(line.system_qty),
		"counted_qty": flt(line.counted_qty) if line.counted else None,
		"counted": line.counted,
		"variance_qty": flt(line.variance_qty),
		"valuation_rate": flt(line.valuation_rate),
		"variance_value": flt(line.variance_value),
		"rounds": len(counts),
		"earlier": ", ".join(_("R{0}: {1}").format(r, frappe.format(q, "Float")) for r, q in counts[:-1]),
		"recount": line.recount,
		"decision": line.decision,
		"reason": line.reason,
	}


def _rounds(count):
	"""{line_id: [(round, qty), ...]} from the count history."""
	rounds = {}
	for h in sorted(count.history, key=lambda h: h.round):
		rounds.setdefault(h.line_id, []).append((h.round, h.counted_qty))
	return rounds


def _summary(count):
	absolute = sum(abs(flt(line.variance_value)) for line in count.items)
	return [
		{"label": _("Lines"), "value": count.lines, "datatype": "Int"},
		{"label": _("Lines with variance"), "value": count.lines_with_variance, "datatype": "Int", "indicator": "Orange"},
		{"label": _("Net variance value"), "value": count.variance_value, "datatype": "Currency"},
		{"label": _("Absolute variance value"), "value": absolute, "datatype": "Currency"},
	]


def _columns():
	def col(fieldname, label, fieldtype="Data", width=110, **kw):
		return {"fieldname": fieldname, "label": _(label), "fieldtype": fieldtype, "width": width, **kw}

	return [
		col("compartment", "Compartment", width=140),
		col("item_code", "Item", "Link", 140, options="Item"),
		col("item_name", "Item Name", width=200),
		col("item_group", "Item Group", "Link", 130, options="Item Group"),
		col("stock_uom", "UOM", width=70),
		col("system_qty", "System Qty", "Float", 100),
		col("counted_qty", "Counted Qty", "Float", 100),
		col("variance_qty", "Variance Qty", "Float", 100),
		col("valuation_rate", "Valuation Rate", "Currency", 110),
		col("variance_value", "Variance Value", "Currency", 120),
		col("rounds", "Rounds", "Int", 70),
		col("earlier", "Earlier Counts", width=140),
		col("recount", "Recount", "Check", 70),
		col("decision", "Decision", width=130),
		col("reason", "Reason", "Link", 140, options="Stock Count Reason"),
	]
