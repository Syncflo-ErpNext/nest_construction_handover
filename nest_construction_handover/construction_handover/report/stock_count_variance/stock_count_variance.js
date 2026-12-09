frappe.query_reports['Stock Count Variance'] = {
	filters: [
		{ fieldname: 'stock_count', label: __('Stock Count'), fieldtype: 'Link', options: 'Stock Count', reqd: 1 },
		{ fieldname: 'only_variances', label: __('Only variances'), fieldtype: 'Check', default: 1 }
	],
	formatter: function(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (data && ['variance_qty', 'variance_value'].includes(column.fieldname) && data[column.fieldname]) {
			value = '<span style="color: var(' + (data[column.fieldname] < 0 ? '--red-600' : '--green-600') + ')">' + value + '</span>';
		}
		return value;
	}
};
