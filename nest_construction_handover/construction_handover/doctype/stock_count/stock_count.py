"""Stock Count: one warehouse (or one van) counted blind by its own user.

Draft -> Counting -> Submitted -> (Recount -> Submitted)... -> Closed, or
Cancelled. Every step is an action method below, called from
nest_construction_handover.counts.api after it has checked who is asking.
The form itself may only be saved in Draft (warehouse, counter, notes) and in
Submitted (the manager's decision and reason on each line).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from nest_construction_handover.counts import close, notify, places
from nest_construction_handover.counts.lines import CountLines

EPSILON = 1e-9
# Line fields the form may never change: they come from the snapshot and the counter.
LOCKED = ("item_code", "warehouse", "system_qty", "valuation_rate", "counted", "counted_qty", "recount")


class StockCount(Document):
	def validate(self):
		places.check_count_warehouse(self.warehouse)
		self.is_van = 1 if places.is_van(self.warehouse) else 0
		if not self.flags.via_action:
			self.guard_form_save()
		self.set_totals()

	def on_trash(self):
		if self.status != "Draft":
			frappe.throw(_("Only a Draft count can be deleted. Cancel it instead."))

	# ---- actions --------------------------------------------------------

	def load_lines(self):
		self.expect("Draft")
		CountLines(self).fill_from_bins()
		self.save_action()

	def release(self):
		self.expect("Draft")
		self.check_can_release()
		CountLines(self).fill_from_bins(lock=True)
		now = now_datetime()
		self.update({"status": "Counting", "round": 1, "snapshot_at": now, "released_by": frappe.session.user, "released_at": now})
		self.save_action()
		notify.counter(self, _("Stock count {0} for {1} is ready to count").format(self.name, self.warehouse))

	def save_counts(self, rows):
		self.expect("Counting", "Recount")
		saved = CountLines(self).apply(rows)
		self.save_action()
		return {"saved": saved, **self.progress()}

	def submit_count(self):
		self.expect("Counting", "Recount")
		todo = [row for row in self.round_lines() if not row.counted]
		if todo:
			frappe.throw(_("{0} lines are not counted yet.").format(len(todo)))
		self.log_round()
		self.update({"status": "Submitted", "submitted_by": frappe.session.user, "submitted_at": now_datetime()})
		self.save_action()
		notify.managers(self, _("Stock count {0} for {1} was submitted").format(self.name, self.warehouse))

	def request_recount(self, line_ids):
		self.expect("Submitted")
		wanted = set(line_ids)
		if not wanted:
			frappe.throw(_("Pick at least one line to recount."))
		for row in self.items:
			row.recount = 1 if row.line_id in wanted else 0
			if row.recount:
				row.counted, row.counted_qty = 0, None
		self.update({"status": "Recount", "round": self.round + 1})
		self.save_action()
		notify.counter(self, _("Stock count {0}: {1} lines to recount").format(self.name, len(wanted)))

	def close_off(self):
		self.expect("Submitted")
		if self.counter == frappe.session.user:
			frappe.throw(_("You counted this stock. Another Stock Manager must close it off."))
		close.check_decisions(self)
		self.stock_reconciliation = close.make_reconciliation(self)
		self.update({"status": "Closed", "closed_by": frappe.session.user, "closed_at": now_datetime()})
		self.save_action()

	def cancel_count(self, reason):
		self.expect("Draft", *places.OPEN)
		if not (reason or "").strip():
			frappe.throw(_("Give a reason to cancel the count."))
		was_open = self.status in places.OPEN
		self.update({"status": "Cancelled", "cancel_reason": reason.strip()})
		self.save_action()
		if was_open:
			notify.counter(self, _("Stock count {0} for {1} was cancelled").format(self.name, self.warehouse))

	# ---- helpers --------------------------------------------------------

	def round_lines(self):
		"""The lines the counter works on now: all of them, or the recount lines."""
		if self.status == "Recount":
			return [row for row in self.items if row.recount]
		return list(self.items)

	def progress(self):
		lines = self.round_lines()
		return {"lines": len(lines), "counted": sum(1 for row in lines if row.counted)}

	def expect(self, *statuses):
		if self.status not in statuses:
			frappe.throw(_("Stock count {0} is {1}. This needs it to be {2}.").format(self.name, _(self.status), " / ".join(_(s) for s in statuses)))

	def save_action(self):
		self.flags.via_action = True
		self.save(ignore_permissions=True)

	def check_can_release(self):
		if not self.counter:
			frappe.throw(_("Pick the counter first."))
		if "Stock User" not in frappe.get_roles(self.counter):
			frappe.throw(_("{0} needs the Stock User role to count.").format(self.counter))
		covered = [self.warehouse, *places.stock_warehouses(self.warehouse)]
		frozen = places.frozen_map(ignore=self.name)
		busy = sorted({frozen[w] for w in covered if w in frozen})
		if busy:
			frappe.throw(_("{0} is already being counted on {1}.").format(self.warehouse, ", ".join(busy)))
		dockets = frappe.get_all(
			"Stock Handover Docket",
			filters={"status": "Open"},
			or_filters={"from_warehouse": ["in", covered], "to_warehouse": ["in", covered]},
			pluck="name",
		)
		if dockets:
			frappe.throw(_("Finish or withdraw these open handovers first: {0}").format(", ".join(dockets)))

	def log_round(self):
		now = now_datetime()
		for row in self.round_lines():
			self.append("history", {
				"line_id": row.line_id, "item_code": row.item_code, "warehouse": row.warehouse, "round": self.round,
				"counted_qty": row.counted_qty, "counted_by": frappe.session.user, "counted_at": now,
				"source": row.count_source or "Desk",
			})

	def set_totals(self):
		self.lines = len(self.items)
		self.lines_counted = sum(1 for row in self.items if row.counted)
		self.lines_with_variance, self.variance_value = 0, 0
		for row in self.items:
			row.variance_qty = flt(row.counted_qty) - flt(row.system_qty) if row.counted else 0
			row.variance_value = flt(row.variance_qty) * flt(row.valuation_rate)
			if abs(row.variance_qty) > EPSILON:
				self.lines_with_variance += 1
				self.variance_value += row.variance_value

	def guard_form_save(self):
		"""Status changes only through actions. The form edits Draft and Submitted counts."""
		if self.is_new():
			self.status, self.round = "Draft", 0
			return
		before = self.get_doc_before_save()
		if before.status != self.status:
			frappe.throw(_("The status changes only with the buttons on the form."))
		if self.status == "Draft":
			if before.warehouse != self.warehouse:
				self.items = []
			return
		if self.status != "Submitted":
			frappe.throw(_("A count that is {0} cannot be edited.").format(_(self.status)))
		if _locked_rows(before) != _locked_rows(self):
			frappe.throw(_("Counts and system quantities cannot be edited. Only the decision, reason and note."))


def _locked_rows(doc):
	return {row.line_id: tuple(flt(row.get(f)) if f in ("system_qty", "valuation_rate", "counted_qty") else row.get(f) for f in LOCKED) for row in doc.items}
