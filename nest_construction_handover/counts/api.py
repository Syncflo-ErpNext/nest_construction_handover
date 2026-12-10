"""Whitelisted methods for stock counts: the Stock Manager's and the counter's.

Each one checks who is asking, then calls an action on the Stock Count. The
counter's methods never return the system quantity or the variance: the count
is blind.
"""

import json

import frappe
from frappe import _

from nest_construction_handover.counts import places, sheet

COUNT = "Stock Count"
MANAGERS = {"Stock Manager", "System Manager"}


# ---- Stock Manager ----------------------------------------------------------


@frappe.whitelist(methods=["GET"])
def default_counter(warehouse: str) -> list[str]:
	"""The users assigned to the warehouse (or to the van)."""
	_require_manager()
	return places.assigned_users(warehouse)


@frappe.whitelist(methods=["GET", "POST"])
@frappe.validate_and_sanitize_search_inputs
def warehouse_query(doctype: str, txt: str, searchfield: str, start: int, page_len: int, filters: dict | None = None) -> list:
	"""Warehouses a count can cover: any leaf that is not part of a van, and whole vans."""
	W = frappe.qb.DocType("Warehouse")
	Parent = frappe.qb.DocType("Warehouse").as_("parent")
	return (
		frappe.qb.from_(W)
		.left_join(Parent).on(Parent.name == W.parent_warehouse)
		.select(W.name, W.handover_role)
		.where(W.disabled == 0)
		.where(W.name.like(f"%{txt}%"))
		.where(
			((W.is_group == 0) & ((Parent.handover_role.isnull()) | (Parent.handover_role != "Van") | (Parent.is_group == 0)))
			| ((W.is_group == 1) & (W.handover_role == "Van"))
		)
		.orderby(W.name)
		.limit(page_len)
		.offset(start)
		.run()
	)


@frappe.whitelist(methods=["POST"])
def load_lines(name: str) -> None:
	_manager_count(name).load_lines()


@frappe.whitelist(methods=["POST"])
def release(name: str) -> None:
	_manager_count(name).release()


@frappe.whitelist(methods=["POST"])
def request_recount(name: str, line_ids: str | list) -> None:
	_manager_count(name).request_recount(_list(line_ids))


@frappe.whitelist(methods=["POST"])
def close_off(name: str) -> str | None:
	count = _manager_count(name)
	count.close_off()
	return count.stock_reconciliation


@frappe.whitelist(methods=["POST"])
def cancel(name: str, reason: str) -> None:
	_manager_count(name).cancel_count(reason)


# ---- counter ----------------------------------------------------------------


@frappe.whitelist(methods=["GET"])
def my_counts() -> list[dict]:
	"""Counts waiting for me to count or recount."""
	return open_counts_for(frappe.session.user)


@frappe.whitelist(methods=["GET"])
def lines(name: str) -> dict:
	"""The lines to count now. No system quantity, no variance."""
	count = _counter_count(name, lock=False)
	compartments = []
	if count.is_van:
		compartments = [{"warehouse": w, "label": places.compartment(w)} for w in places.stock_warehouses(count.warehouse)]
	return {
		"name": count.name,
		"warehouse": count.warehouse,
		"status": count.status,
		"round": count.round,
		"is_van": count.is_van,
		"compartments": compartments,
		"lines": [_public_line(row) for row in count.round_lines()],
	}


@frappe.whitelist(methods=["POST"])
def save_counts(name: str, rows: str | list, source: str = "Phone") -> dict:
	if source not in ("Phone", "Desk"):
		frappe.throw(_("Unknown source {0}").format(source))
	rows = [dict(row, source=source) for row in _list(rows)]
	return _counter_count(name).save_counts(rows)


@frappe.whitelist(methods=["POST"])
def submit_count(name: str) -> None:
	_counter_count(name).submit_count()


@frappe.whitelist(methods=["GET"])
def download_sheet(name: str) -> None:
	count = frappe.get_doc(COUNT, name)
	if not (_is_manager() or count.counter == frappe.session.user):
		frappe.throw(_("Only the counter or a Stock Manager can download this count."), frappe.PermissionError)
	count.expect("Counting", "Recount")
	sheet.send_sheet(count)


@frappe.whitelist(methods=["POST"])
def upload_sheet(name: str, file_url: str) -> dict:
	count = _counter_count(name)
	rows = sheet.read_sheet(count, file_url)
	return count.save_counts(rows)


# ---- used by the phone screen and the permission hooks ----------------------


def open_counts_for(user):
	return frappe.get_all(
		COUNT,
		filters={"counter": user, "status": ["in", ("Counting", "Recount")]},
		fields=["name", "warehouse", "status", "round", "lines", "lines_counted", "released_at"],
		order_by="released_at asc",
	)


def has_permission(doc, ptype=None, user=None):
	user = user or frappe.session.user
	if _is_manager(user):
		return True
	return doc.counter == user


def permission_query(user=None):
	user = user or frappe.session.user
	if _is_manager(user):
		return ""
	return f"`tabStock Count`.`counter` = {frappe.db.escape(user)}"


# ---- home tile --------------------------------------------------------------

# Open statuses on the Stock Count tile, in workflow order. Colours match the list view.
TILE_STATUSES = (("Draft", "#667085"), ("Counting", "#F79009"), ("Recount", "#7A5AF8"), ("Submitted", "#2E90FA"))


@frappe.whitelist(methods=["GET", "POST"])
def tile_counts() -> dict | int:
	"""Badges on the Stock Count tile: open counts per status. 0 (no badge) for anyone else."""
	if not _is_manager():
		return 0
	return {
		"counts": [
			{"value": frappe.db.count(COUNT, {"status": status}), "color": color, "title": _(status)}
			for status, color in TILE_STATUSES
		]
	}


# ---- helpers ----------------------------------------------------------------


def _manager_count(name):
	_require_manager()
	return frappe.get_doc(COUNT, name, for_update=True)


def _counter_count(name, lock=True):
	count = frappe.get_doc(COUNT, name, for_update=lock)
	if count.counter != frappe.session.user:
		frappe.throw(_("Only {0} can count {1}.").format(count.counter, count.name), frappe.PermissionError)
	count.expect("Counting", "Recount")
	return count


def _require_manager():
	if not _is_manager():
		frappe.throw(_("Only a Stock Manager can do this."), frappe.PermissionError)


def _is_manager(user=None):
	return bool(MANAGERS & set(frappe.get_roles(user)))


def _public_line(row):
	return {
		"line_id": row.line_id,
		"item_code": row.item_code,
		"item_name": row.item_name,
		"item_group": row.item_group,
		"stock_uom": row.stock_uom,
		"warehouse": row.warehouse,
		"compartment": row.compartment,
		"counted": row.counted,
		"counted_qty": row.counted_qty if row.counted else None,
		"added": row.added_by_counter,
	}


def _list(value):
	if isinstance(value, str):
		value = json.loads(value or "[]")
	if not isinstance(value, list):
		frappe.throw(_("Expected a list."))
	return value
