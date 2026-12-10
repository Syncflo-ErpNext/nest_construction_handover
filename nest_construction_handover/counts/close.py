"""Close-off: every variance has a decision and a reason, then a draft Stock Reconciliation.

The draft is not submitted. Submitting it later moves the stock, and
erpnext_sbca then sends it to Sage (Stock Reconciliation on_submit).
"""

import frappe
from frappe import _
from frappe.utils import flt, nowtime, today

EPSILON = 1e-9
ADJUST = "Adjust to count"


def check_decisions(count):
	problems = []
	for row in count.items:
		if not row.counted:
			problems.append(_("{0}: not counted").format(row.item_code))
		elif abs(flt(row.variance_qty)) > EPSILON:
			if not row.decision:
				problems.append(_("{0}: pick Adjust to count or Keep system qty").format(row.item_code))
			if not row.reason:
				problems.append(_("{0}: give a reason").format(row.item_code))
			elif frappe.db.get_value("Stock Count Reason", row.reason, "disabled"):
				problems.append(_("{0}: reason {1} is disabled").format(row.item_code, row.reason))
	if problems:
		frappe.throw("<br>".join(problems), title=_("The count cannot be closed yet"))


def make_reconciliation(count):
	"""A draft Stock Reconciliation of the lines marked Adjust to count, or None."""
	lines = [row for row in count.items if row.decision == ADJUST and abs(flt(row.variance_qty)) > EPSILON]
	if not lines:
		return None
	sr = frappe.new_doc("Stock Reconciliation")
	sr.update({
		"company": count.company,
		# Never "Opening Stock": erpnext_sbca does not send that purpose to Sage.
		"purpose": "Stock Reconciliation",
		"set_posting_time": 1,
		"posting_date": today(),
		"posting_time": nowtime(),
		"stock_count": count.name,
	})
	for row in lines:
		sr.append("items", {
			"item_code": row.item_code,
			"warehouse": row.warehouse,
			"qty": flt(row.counted_qty),
			"valuation_rate": flt(row.valuation_rate) or None,
			"stock_count_reason": row.reason,
			"stock_count_note": row.reason_note,
		})
	# The warehouse is still frozen until this count is marked Closed.
	frappe.flags.nch_closing_count = count.name
	try:
		sr.insert()
	finally:
		frappe.flags.nch_closing_count = None
	return sr.name
