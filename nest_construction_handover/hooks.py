app_name        = "nest_construction_handover"
app_title       = "Nest Construction Handover"
app_publisher   = "NestERP / Syncflo"
app_description = "Two-signature stock handover dockets between main store, vans and site stores, built to work with no signal."
app_email       = "ops@syncflo.co.za"
app_license     = "Proprietary"
app_icon        = "octicon octicon-arrow-switch"

# Custom fields on Warehouse and User. See install.py. Re-applied on migrate so
# fields added later reach sites that already have the app.
after_install = "nest_construction_handover.install.after_install"
after_migrate = "nest_construction_handover.install.after_install"

# Installable as a phone app, and phones open the person's own field screen.
# See public/js/nch_pwa.js, public/js/nch_mobile.js and mobile.py.
app_include_js = [
	"/assets/nest_construction_handover/js/nch_pwa.js",
	"/assets/nest_construction_handover/js/nch_mobile.js",
	# Helpers shared by the Van & Site Stock and Stock Locations pages. A bundle, so
	# every build gets a new URL: plain /assets files are cached by browsers for a year.
	"nch_stock.bundle.js",
	# The Stock Count screens of Van & Site Stock.
	"nch_count.bundle.js",
	# The status legend under the Stock Count tile on the home page.
	"nch_home.bundle.js",
]
web_include_js = ["/assets/nest_construction_handover/js/nch_pwa.js"]
boot_session = "nest_construction_handover.mobile.boot_session"

# Stock counts. A warehouse being counted is frozen: no stock document may touch
# it until the count is closed or cancelled. See counts/places.py.
_FREEZE = "nest_construction_handover.counts.places.block_frozen_stock"
doc_events = {
	doctype: {"validate": _FREEZE, "before_cancel": _FREEZE}
	for doctype in (
		"Stock Entry",
		"Stock Reconciliation",
		"Delivery Note",
		"Purchase Receipt",
		"Purchase Invoice",
		"Sales Invoice",
	)
}

# A Stock User sees only the counts they are the counter of.
has_permission = {"Stock Count": "nest_construction_handover.counts.api.has_permission"}
permission_query_conditions = {"Stock Count": "nest_construction_handover.counts.api.permission_query"}
