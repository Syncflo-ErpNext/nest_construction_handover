// Stock Count: the Stock Manager's form, and the counter's desk view (Excel).
// Every status change goes through nest_construction_handover.counts.api.

const NCH_COUNT_API = 'nest_construction_handover.counts.api.';
const NCH_COUNT_OPEN = ['Counting', 'Submitted', 'Recount'];

frappe.ui.form.on('Stock Count', {
	refresh(frm) {
		const s = frm.doc.status;
		const manager = frappe.user.has_role(['Stock Manager', 'System Manager']);
		const counter = frm.doc.counter === frappe.session.user;
		nch_count.lock_grid(frm, manager && s === 'Submitted');
		if (frm.is_new()) return;
		if (manager && s === 'Draft') nch_count.draft_buttons(frm);
		if (counter && (s === 'Counting' || s === 'Recount')) nch_count.counter_buttons(frm);
		if (manager && s === 'Submitted') nch_count.review_buttons(frm);
		if (manager && (s === 'Draft' || NCH_COUNT_OPEN.includes(s))) {
			frm.add_custom_button(__('Cancel Count'), () => nch_count.cancel(frm));
		}
		nch_count.intro(frm, manager, counter);
	},

	warehouse(frm) {
		if (!frm.doc.warehouse) return;
		frappe.call({ method: NCH_COUNT_API + 'default_counter', type: 'GET', args: { warehouse: frm.doc.warehouse } }).then((r) => {
			const users = r.message || [];
			if (users.length === 1) frm.set_value('counter', users[0]);
			else if (users.length > 1) frappe.show_alert({ message: __('Several users work from {0}: {1}. Pick the counter.', [frm.doc.warehouse, users.join(', ')]), indicator: 'orange' }, 8);
			else frappe.show_alert({ message: __('Nobody has {0} as Assigned Warehouse. Pick the counter.', [frm.doc.warehouse]), indicator: 'orange' }, 8);
		});
	}
});

const nch_count = {
	act(frm, method, args, message) {
		return frappe.call({ method: NCH_COUNT_API + method, args: Object.assign({ name: frm.doc.name }, args || {}), freeze: true }).then((r) => {
			if (message) frappe.show_alert({ message: message, indicator: 'green' });
			frm.reload_doc();
			return r.message;
		});
	},

	draft_buttons(frm) {
		frm.add_custom_button(__('Load Lines'), () => nch_count.act(frm, 'load_lines', {}, __('Lines loaded')));
		frm.add_custom_button(__('Release to Counter'), () => {
			frappe.confirm(__('Release {0} to {1}? The system quantities are taken now, and no stock can move in or out of {2} until the count is closed.', [frm.doc.name, frm.doc.counter || '?', frm.doc.warehouse]), () => {
				nch_count.act(frm, 'release', {}, __('Released'));
			});
		}).addClass('btn-primary');
	},

	counter_buttons(frm) {
		frm.add_custom_button(__('Download Sheet'), () => {
			window.open('/api/method/' + NCH_COUNT_API + 'download_sheet?name=' + encodeURIComponent(frm.doc.name));
		}, __('Excel'));
		frm.add_custom_button(__('Upload Count'), () => nch_count.upload(frm), __('Excel'));
		frm.add_custom_button(__('Count on Phone'), () => frappe.set_route('van-site-stock', 'count'));
		frm.add_custom_button(__('Submit Count'), () => {
			frappe.confirm(__('Submit your count for {0}? You cannot change it after this.', [frm.doc.name]), () => {
				nch_count.act(frm, 'submit_count', {}, __('Submitted'));
			});
		}).addClass('btn-primary');
	},

	upload(frm) {
		// Not attached to the count: the counter may only read it. The server deletes it once read.
		new frappe.ui.FileUploader({
			make_attachments_public: false,
			restrictions: { allowed_file_types: ['.xlsx'] },
			on_success(file) {
				nch_count.act(frm, 'upload_sheet', { file_url: file.file_url }).then((r) => {
					if (r) frappe.msgprint(__('{0} lines saved. {1} of {2} counted. Press Submit Count when all are counted.', [r.saved, r.counted, r.lines]));
				});
			}
		});
	},

	review_buttons(frm) {
		frm.add_custom_button(__('Variance Report'), () => frappe.set_route('query-report', 'Stock Count Variance', { stock_count: frm.doc.name }));
		frm.add_custom_button(__('Request Recount'), () => nch_count.recount(frm));
		frm.add_custom_button(__('Close Off'), () => {
			if (frm.is_dirty()) { frappe.msgprint(__('Save the decisions and reasons first.')); return; }
			frappe.confirm(__('Close off {0}? A draft Stock Reconciliation is made for the lines marked Adjust to count, and {1} is unfrozen.', [frm.doc.name, frm.doc.warehouse]), () => {
				nch_count.act(frm, 'close_off', {}, __('Closed'));
			});
		}).addClass('btn-primary');
	},

	recount(frm) {
		const lines = frm.doc.items.filter((l) => Math.abs(flt(l.variance_qty)) > 1e-9);
		if (!lines.length) { frappe.msgprint(__('No line has a variance.')); return; }
		const d = new frappe.ui.Dialog({
			title: __('Lines to recount'),
			fields: [{ fieldtype: 'HTML', fieldname: 'list' }],
			primary_action_label: __('Send for Recount'),
			primary_action() {
				const ids = d.$wrapper.find('[data-line]:checked').map(function() { return $(this).attr('data-line'); }).get();
				if (!ids.length) { frappe.msgprint(__('Tick at least one line.')); return; }
				d.hide();
				nch_count.act(frm, 'request_recount', { line_ids: JSON.stringify(ids) }, __('Sent back to {0}', [frm.doc.counter]));
			}
		});
		d.fields_dict.list.$wrapper.html([
			'<label class="d-block mb-2"><input type="checkbox" data-all checked> <b>' + __('All lines with a variance ({0})', [lines.length]) + '</b></label>',
			lines.map((l) => '<label class="d-block"><input type="checkbox" data-line="' + frappe.utils.escape_html(l.line_id) + '" checked> ' +
				frappe.utils.escape_html([l.compartment, l.item_code, l.item_name].filter(Boolean).join(' · ')) +
				' <span class="text-muted">(' + __('variance {0}', [format_number(l.variance_qty)]) + ')</span></label>').join('')
		].join(''));
		d.$wrapper.find('[data-all]').on('change', function() { d.$wrapper.find('[data-line]').prop('checked', this.checked); });
		d.show();
	},

	cancel(frm) {
		frappe.prompt({ fieldtype: 'Small Text', fieldname: 'reason', label: __('Why is this count cancelled?'), reqd: 1 }, (v) => {
			nch_count.act(frm, 'cancel', { reason: v.reason }, __('Cancelled'));
		}, __('Cancel {0}', [frm.doc.name]), __('Cancel Count'));
	},

	// The manager sets decision and reason on each line in Submitted, and nothing else.
	lock_grid(frm, review) {
		const grid = frm.fields_dict.items.grid;
		['decision', 'reason', 'reason_note'].forEach((f) => grid.update_docfield_property(f, 'read_only', review ? 0 : 1));
		grid.cannot_add_rows = true;
		frm.set_df_property('items', 'cannot_delete_rows', 1);
		frm.set_df_property('warehouse', 'read_only', frm.doc.status !== 'Draft');
		frm.set_df_property('counter', 'read_only', frm.doc.status !== 'Draft');
		frm.set_query('reason', 'items', () => ({ filters: { disabled: 0 } }));
		frm.set_query('warehouse', () => ({ query: NCH_COUNT_API + 'warehouse_query' }));
		frm.set_query('counter', () => ({ query: 'frappe.core.doctype.user.user.user_query' }));
	},

	intro(frm, manager, counter) {
		const s = frm.doc.status;
		const text = {
			Draft: manager && __('Pick the warehouse and the counter, then Release. Release loads every item with stock records in the warehouse.'),
			Counting: counter ? __('Count every line: on the phone (Van & Site Stock, Stock Count), or Excel: Download Sheet, fill in Counted Qty, Upload Count. Then Submit Count.') : __('Waiting for {0} to count.', [frm.doc.counter]),
			Recount: counter ? __('Recount the lines shown, then Submit Count.') : __('Waiting for {0} to recount.', [frm.doc.counter]),
			Submitted: manager && __('Check the Variance Report. Recount lines if needed, or set a Decision and Reason on every line with a variance, Save, then Close Off.')
		}[s];
		if (text) frm.set_intro(text, s === 'Submitted' ? 'blue' : 'orange');
	}
};
