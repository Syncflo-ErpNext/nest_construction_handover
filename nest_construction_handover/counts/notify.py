"""In-app (bell) notifications for stock counts. No email."""

import frappe
from frappe.utils.user import get_users_with_role


def counter(count, subject):
	_send([count.counter], subject, count)


def managers(count, subject):
	_send(get_users_with_role("Stock Manager"), subject, count)


def _send(users, subject, count):
	for user in set(users):
		if not user or user in ("Administrator", "Guest") or user == frappe.session.user:
			continue
		frappe.get_doc({
			"doctype": "Notification Log",
			"for_user": user,
			"from_user": frappe.session.user,
			"type": "Alert",
			"document_type": count.doctype,
			"document_name": count.name,
			"subject": subject,
		}).insert(ignore_permissions=True)
