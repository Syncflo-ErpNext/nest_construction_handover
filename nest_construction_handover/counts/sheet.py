"""The Excel count sheet: download it blank, count, upload it back.

Only the Counted Qty column (and the blank rows at the bottom, for items found
that are not listed) can be typed in. Rows are matched on Line ID.
"""

from io import BytesIO

import frappe
from frappe import _
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Protection
from openpyxl.worksheet.datavalidation import DataValidation

HEADERS = ("Line ID", "Compartment", "Item Code", "Item Name", "Item Group", "UOM", "Counted Qty")
QTY_COL = 7
FIRST_ROW = 7  # after the title block and the header row
SPARE_ROWS = 30
OPEN = Protection(locked=False)
INPUT_FILL = PatternFill("solid", fgColor="FFF7D6")


def send_sheet(count):
	frappe.response.filename = f"{count.name}-round{count.round}.xlsx"
	frappe.response.filecontent = build_sheet(count)
	frappe.response.type = "binary"


def build_sheet(count):
	wb = Workbook()
	ws = wb.active
	ws.title = "Count"
	_title_block(ws, count)
	ws.append(list(HEADERS))
	for cell in ws[FIRST_ROW - 1]:
		cell.font = Font(bold=True)
	for row in count.round_lines():
		ws.append([row.line_id, row.compartment, row.item_code, row.item_name, row.item_group, row.stock_uom, row.counted_qty if row.counted else None])
	_open_cells(ws, count)
	for col, width in zip("ABCDEFG", (11, 18, 18, 40, 20, 8, 13)):
		ws.column_dimensions[col].width = width
	ws.freeze_panes = f"A{FIRST_ROW}"
	ws.protection.sheet = True
	out = BytesIO()
	wb.save(out)
	return out.getvalue()


def read_sheet(count, file_url):
	"""Rows for CountLines.apply, from a sheet the counter uploaded. Throws on the wrong count or round.

	The counter cannot attach files to the count (they only read it), so the
	sheet comes as their own unattached private file, which is deleted once read.
	"""
	file = frappe.get_doc("File", {"file_url": file_url})
	if file.owner != frappe.session.user:
		frappe.throw(_("Upload your own sheet."), frappe.PermissionError)
	content = file.get_content()
	file.delete(ignore_permissions=True)
	try:
		ws = load_workbook(BytesIO(content), data_only=True).active
	except Exception:
		frappe.throw(_("This is not an Excel (.xlsx) file."))
	if (ws["B1"].value, _int(ws["B3"].value)) != (count.name, count.round):
		frappe.throw(_("This sheet is for {0} round {1}. Download the sheet for {2} round {3}.").format(
			ws["B1"].value, ws["B3"].value, count.name, count.round))
	rows = []
	for n, values in enumerate(ws.iter_rows(min_row=FIRST_ROW, max_col=QTY_COL, values_only=True), FIRST_ROW):
		line_id, compartment, item_code, _name, _group, _uom, qty = values
		if not (line_id or item_code):
			continue
		if line_id:
			rows.append({"row": n, "line_id": str(line_id).strip(), "qty": qty, "source": "Excel"})
		elif qty not in (None, ""):
			rows.append({"row": n, "item_code": str(item_code).strip(), "warehouse": compartment, "qty": qty, "source": "Excel"})
	if not rows:
		frappe.throw(_("The sheet has no lines."))
	return rows


def _title_block(ws, count):
	for label, value in (
		("Stock Count", count.name),
		("Warehouse", count.warehouse),
		("Round", count.round),
		("Counter", count.counter),
		("How", "Fill in Counted Qty only. Found an item that is not listed? Add it in a blank row at the bottom: Item Code, Compartment (vans), Counted Qty."),
	):
		ws.append([label, value])
		ws.cell(ws.max_row, 1).font = Font(bold=True)


def _open_cells(ws, count):
	"""Unlock Counted Qty, and Compartment + Item Code on the spare rows."""
	last = ws.max_row
	qty_rule = DataValidation(type="decimal", operator="greaterThanOrEqual", formula1="0", allow_blank=True)
	qty_rule.error = "Enter a number, 0 or more."
	ws.add_data_validation(qty_rule)
	qty_rule.add(f"G{FIRST_ROW}:G{last + SPARE_ROWS}")
	for r in range(FIRST_ROW, last + SPARE_ROWS + 1):
		_unlock(ws.cell(r, QTY_COL))
		if r > last:
			_unlock(ws.cell(r, 3))
			if count.is_van:
				_unlock(ws.cell(r, 2))


def _unlock(cell):
	cell.protection = OPEN
	cell.fill = INPUT_FILL


def _int(value):
	try:
		return int(value)
	except (TypeError, ValueError):
		return None
