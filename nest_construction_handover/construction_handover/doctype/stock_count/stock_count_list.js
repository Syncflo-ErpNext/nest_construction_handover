frappe.listview_settings['Stock Count'] = {
	get_indicator(doc) {
		const colour = { Draft: 'gray', Counting: 'orange', Recount: 'orange', Submitted: 'blue', Closed: 'green', Cancelled: 'red' }[doc.status];
		return [__(doc.status), colour, 'status,=,' + doc.status];
	}
};
