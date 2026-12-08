"""Site Kit: a default list of what one site on a project needs.

The Van & Site Stock screen fills its lists from it (field.py): Book stock to a
project takes the kit times how many kits, Issue to Van asks how many kits go on
each van, Deliver to a site fills one kit. People change any line from there.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class SiteKit(Document):
	def validate(self):
		from nest_construction_handover.field import _usable

		seen = set()
		for row in self.items:
			if flt(row.qty) <= 0:
				frappe.throw(_("Row {0}: enter how many of {1} one site needs.").format(row.idx, row.item_code))
			if row.item_code in seen:
				frappe.throw(_("{0} is on the kit twice. Put it on one row.").format(row.item_code))
			seen.add(row.item_code)
		# Only what the screen can move: stock items, not tracked by serial or batch number.
		_usable([row.item_code for row in self.items])
