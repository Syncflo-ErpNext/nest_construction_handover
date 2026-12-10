# Stock Count (Stock Reconciliation Workflow): Implementation Plan

Status: built on 2026-12-09. See section 14 for where the build differs from the plan.
App: `nest_construction_handover`. Site: `comstruct.localhost`.

## 1. Goal

A Stock Manager starts a stock count for one warehouse. The warehouse's user
counts it blind, on the phone or from an Excel sheet, and submits. The Stock
Manager reviews the variances, sends lines back for recount when needed, gives a
reason for each variance and closes the count off. Close-off makes a **draft**
ERPNext Stock Reconciliation.

The Sage step is out of scope for now. When somebody submits the draft Stock
Reconciliation, `erpnext_sbca` sends it to Sage through its existing
`Stock Reconciliation.on_submit` hook (`erpnext_sbca.API.stock_adjustment.post_stock_reconciliation`).
This plan does not change that hook.

## 2. Decisions

| Topic | Decision |
|---|---|
| Scope | One warehouse per count. |
| Vans | Pick the van (the group warehouse). The sheet lists all four compartments, grouped by compartment. |
| Lines | Every `Bin` in the warehouse (or in the van's compartments), zero and negative bins included. |
| Added lines | The counter can add an item that is not listed (expected qty 0). In a van, the counter picks the compartment. |
| Counter | Defaults to the user whose **Assigned Warehouse** (`User.custom_assigned_warehouse`) is the warehouse. If there are several such users or none, the Stock Manager picks one. Only the counter can enter counts. |
| Blind count | Counters never see the system qty or the variance. |
| Snapshot | The system qty is taken when the count is released. |
| Freeze | From release until close-off or cancel, no stock can move in or out of the warehouse. |
| Phone entry | A **Stock Count** tile on the existing Van & Site Stock screen (`/desk/van-site-stock`), with offline save. |
| Desktop entry | Download an `.xlsx` file, fill in **Counted Qty**, upload it. Rows match on line ID. If one row fails, nothing is saved. |
| Admin | Stock Manager (and System Manager). The counter cannot close off their own count. |
| Variance flag | Every line where counted ≠ system qty. The report also shows the variance value. |
| Recount | The admin ticks lines. The counter sees only those lines, blind. Rounds are unlimited, and each round is kept. |
| Line decision | For each line with a variance: **Adjust to count** or **Keep system qty**. Both need a reason. |
| Reasons | A **Stock Count Reason** list that the manager keeps, plus an optional note on each line. |
| Close-off | Makes a draft Stock Reconciliation with the lines marked **Adjust to count**. Nothing posts and nothing goes to Sage. |
| Notifications | In-app only (bell and the phone inbox). No email. |
| Cancel | A Stock Manager can cancel at any stage before close-off. A reason is required. Cancel lifts the freeze and keeps the counts. |

## 3. Workflow

```
Draft ──Release──▶ Counting ──Submit──▶ Submitted ──Close off──▶ Closed
                     ▲                      │
                     └──── Request recount ─┘   (Recount status while open)

Any status except Closed ──Cancel──▶ Cancelled
```

| Status | Who acts | What they can do |
|---|---|---|
| Draft | Stock Manager | Pick the warehouse and the counter, load the lines, edit, release, delete. |
| Counting | Counter | Enter counts (phone or Excel), save, submit. |
| Submitted | Stock Manager | Read the variance report, request a recount, set decisions and reasons, close off. |
| Recount | Counter | Count only the ticked lines, then submit again. |
| Closed | none | Read only. Links to the draft Stock Reconciliation. |
| Cancelled | none | Read only. |

Use a `status` Select field and whitelisted methods for each transition. Do not
use Frappe Workflow. This matches the Stock Handover Docket, keeps all rules in
Python, and lets the phone screen call one method for each action. The DocType
is **not** submittable (`is_submittable = 0`); status controls editing.

## 4. Data model

All DocTypes are in module **Construction Handover**.

### 4.1 Stock Count (new)

Naming: `SC-.YYYY.-.#####`.

| Field | Type | Notes |
|---|---|---|
| `status` | Select | Draft, Counting, Submitted, Recount, Closed, Cancelled. Read only. |
| `company` | Link Company | Default from the warehouse. |
| `warehouse` | Link Warehouse | Required. Only a leaf warehouse, or a van group (`is_group = 1` and `handover_role = 'Van'`). |
| `is_van` | Check | Read only. Set from `warehouse`. |
| `counter` | Link User | Required before release. |
| `round` | Int | 0 in Draft, 1 at release, +1 for each recount. |
| `snapshot_at` | Datetime | Set at release. |
| `released_by` / `released_at` | Link User / Datetime | |
| `submitted_by` / `submitted_at` | Link User / Datetime | The last submit. |
| `closed_by` / `closed_at` | Link User / Datetime | |
| `cancel_reason` | Small Text | Required to cancel. |
| `stock_reconciliation` | Link Stock Reconciliation | Set at close-off. |
| `notes` | Small Text | |
| `items` | Table Stock Count Item | |
| `history` | Table Stock Count Entry | One row for each counted line in each round. |
| Totals (read only) | Int / Currency | `lines`, `lines_counted`, `lines_with_variance`, `variance_value`. |

### 4.2 Stock Count Item (new child table)

| Field | Type | Notes |
|---|---|---|
| `line_id` | Data | Short unique key (for example the row `name`). Used in the Excel file. |
| `warehouse` | Link Warehouse | The compartment for vans, else the counted warehouse. |
| `item_code` / `item_name` / `stock_uom` | | |
| `item_group` | Link Item Group | For sorting and filtering. |
| `system_qty` | Float | Snapshot at release. **Hidden from the counter.** |
| `valuation_rate` | Currency | Snapshot at release. Hidden from the counter. |
| `counted_qty` | Float | The latest count. Blank until counted. |
| `counted` | Check | Tells "not counted" apart from a count of 0. |
| `added_by_counter` | Check | The line was added during the count. |
| `variance_qty` / `variance_value` | Float / Currency | Calculated. Hidden from the counter. |
| `recount` | Check | Ticked by the admin. Shows the line in the next round. |
| `decision` | Select | blank, Adjust to count, Keep system qty. |
| `reason` | Link Stock Count Reason | Required when there is a variance at close-off. |
| `reason_note` | Small Text | Optional. |

### 4.3 Stock Count Entry (new child table, history)

One row is added each time the counter submits a line: `line_id`, `round`,
`counted_qty`, `counted_by`, `counted_at`, `source` (Phone or Excel). This is the
audit trail for recounts. Nobody edits it by hand.

### 4.4 Stock Count Reason (new master)

`reason` (Data, unique, the name), `disabled` (Check), `description`. Stock
Manager can write; Stock User can read. Install creates these defaults:
Damaged, Theft / Loss, Booking Error, Found Stock, Expired / Obsolete,
Count Error (Keep System).

### 4.5 Permissions

| DocType | Stock Manager | Stock User | System Manager |
|---|---|---|---|
| Stock Count | Create, read, write, delete (Draft only) | Read, only for counts where they are `counter` | All |
| Stock Count Reason | All | Read | All |

- A `permission_query_conditions` and `has_permission` hook limit Stock Users
  to counts where `counter = user`.
- The counter never writes to the form directly. All writes go through
  whitelisted methods (section 5), which check the role and the status. The
  Stock Count form makes all fields read only for users who are not managers.
- Hidden fields: `system_qty`, `valuation_rate`, `variance_*`, `decision`,
  `reason` and `history` get `permlevel = 1`, which only Stock Manager and
  System Manager can read. The counter's API (`stock_count.lines`) never
  returns them.

## 5. Server code

New module `nest_construction_handover/stock_count.py` holds the whitelisted API.
The DocType controller (`stock_count.py`) holds validation and the status rules.

### 5.1 Manager actions

| Method | Status | What it does |
|---|---|---|
| `load_lines(name)` | Draft | Fills `items` from every `Bin` of the warehouse, or of the van's leaf compartments (`lft`/`rgt` under the group). Skips disabled and non-stock items. Refuses serial- or batch-tracked items, the same rule as the docket screen; there are none on the site today. |
| `default_counter(warehouse)` | Draft | Returns the users whose `custom_assigned_warehouse` is the warehouse. One user fills `counter`; several or none leaves it for the manager. |
| `release(name)` | Draft | Checks that `counter` is set and there are lines. Checks that no other open count covers the same warehouse or compartment. Snapshots `system_qty` and `valuation_rate` from `Bin` (with a row lock, `for_update`). Sets `snapshot_at`, `round = 1` and status Counting. Notifies the counter. |
| `request_recount(name, line_ids)` | Submitted | Ticks `recount` on those lines, clears their `counted`, sets `round += 1`, status Recount. Notifies the counter. |
| `close_off(name)` | Submitted | Checks that every line is counted, and that every line with a variance has `decision` and `reason`. Makes the draft Stock Reconciliation (section 5.4). Sets status Closed and lifts the freeze. |
| `cancel(name, reason)` | not Closed | Sets status Cancelled, stores `cancel_reason`, lifts the freeze, notifies the counter. |

### 5.2 Counter actions

| Method | Status | What it does |
|---|---|---|
| `my_counts()` | any | Open counts where `counter = session user`. Used by the phone tile and its badge. |
| `lines(name)` | Counting / Recount | Returns `line_id`, compartment, item code, name, UOM, group and the counter's own `counted_qty`. In Recount, only lines with `recount = 1`. Never returns system qty. |
| `save_counts(name, rows, source)` | Counting / Recount | Saves `counted_qty` for each `line_id`. Rows with no `line_id` but an `item_code` (and a compartment for vans) become added lines. Can be called many times. Takes a client key so a retry from the offline queue does not save twice. |
| `submit_count(name)` | Counting / Recount | Checks that every line in this round is counted. Writes a history row for each line. Sets status Submitted, `submitted_by` and `submitted_at`. Notifies Stock Managers. |
| `download_sheet(name)` | Counting / Recount | Returns the `.xlsx` file (section 7). |
| `upload_sheet(name, file_url)` | Counting / Recount | Reads the file, checks every row, then calls `save_counts` with `source = "Excel"`. Returns errors by row. If any row fails, nothing is saved. |

Every counter method checks `doc.counter == frappe.session.user`. Managers get
no shortcut, so the person who counts is the person on record.

### 5.3 Freeze

A warehouse is **frozen** while a Stock Count that covers it is in Counting,
Submitted or Recount. For a van, all its compartments are frozen.

- Helper `frozen_count(warehouse) -> name | None`, with a short request cache.
- **Dockets:** in `field.py`, `send`, `issue`, `accept` and the "used on site"
  path refuse any line whose source or target warehouse is frozen. The message
  is: *"<warehouse> is being counted (SC-2026-00012). Stock cannot move until
  the count is closed."*
- **Other stock documents:** add a `validate` hook in `hooks.py` `doc_events` on
  Stock Entry, Stock Reconciliation, Delivery Note, Purchase Receipt, and
  Purchase / Sales Invoice when `update_stock = 1`. The hook refuses any row
  with a frozen `warehouse`, `s_warehouse`, `t_warehouse`, `set_warehouse` or
  `from_warehouse`. It lets through the Stock Reconciliation that close-off
  makes (flag `stock_count` set on it, see 5.4).
- Release checks that no stock document for the warehouse is still a draft in
  the docket flow (open dockets). If one exists, the release is refused and the
  open dockets are listed, so stock is not "spoken for" during the count.

### 5.4 Close-off: draft Stock Reconciliation

- `purpose = "Stock Reconciliation"` (never "Opening Stock": `erpnext_sbca`
  skips that purpose).
- `posting_date` / `posting_time` = close-off time. This is correct because the
  warehouse was frozen from the snapshot until now, so the stock did not move.
- One row for each line with `decision = "Adjust to count"`: `item_code`,
  `warehouse` (the compartment), `qty = counted_qty`, and `valuation_rate` left
  to ERPNext. The line's reason and note go in the row's description field, or
  in a custom field `stock_count_reason`.
- A custom field on Stock Reconciliation, `stock_count` (Link Stock Count, read
  only), is the back link.
- If no line is adjusted, no Stock Reconciliation is made, and the count closes
  with a note.
- The document is inserted and **not submitted**. Submitting it later posts the
  stock and sends it to Sage. That is the "later stage" from the brief.

### 5.5 Notifications

Use `frappe.get_doc({"doctype": "Notification Log", ...})` (the bell):

- Release and recount: to the counter.
- Submit: to every enabled user with the Stock Manager role.
- Cancel: to the counter.

The phone screen badge reads `my_counts()`. No email.

## 6. Phone screen (Van & Site Stock)

Add to `construction_handover/page/van_site_stock/van_site_stock.js`, and to
`field.py` `bootstrap()` so the tile shows without an extra request:

- **Stock Count tile** on the home screen, with a badge for open counts. It
  shows only for users with at least one open count.
- **Count list:** count number, warehouse, round, status ("Count", "Recount").
- **Count screen:**
  - Lines grouped by compartment (vans) or item group. Search box, and barcode
    scan through the existing `resolve_scan`.
  - Each line has a large numeric input. Blank means "not counted". A progress
    bar shows "34 / 80 counted".
  - **Add item** button: item search, and the compartment for vans.
  - Counts are saved on the phone (the same local queue the docket screen uses)
    and sent with `save_counts` when there is signal.
  - **Submit** is enabled when every line in this round is counted. It asks
    "Submit 80 lines?" first.
- No system qty or variance is shown, ever.

## 7. Excel

Use `openpyxl`. It is already installed with Frappe.

**Download** (`SC-2026-00012-round1.xlsx`):

| Line ID | Compartment | Item Code | Item Name | Item Group | UOM | Counted Qty |
|---|---|---|---|---|---|---|

- The header holds the count number, warehouse, round and counter.
- All columns except **Counted Qty** are locked (sheet protection, no
  password). Counted Qty has a decimal data validation (≥ 0).
- In a recount, the file has only the recount lines.
- Blank rows are left at the bottom for added items: Line ID empty, Item Code
  and (for vans) Compartment filled in.

**Upload** (desk form button **Upload Count**, counter only):

- Checks that the count number and round in the header match the open count.
- Errors by row: unknown Line ID, line not in this round, quantity not a number
  or below 0, unknown item, compartment not in this van, the same item twice.
- All or nothing. A good file calls `save_counts`. The counter then presses
  **Submit Count** (upload does not submit).

## 8. Desk form and variance report

**Stock Count form** (`stock_count.js`):

- Draft: **Load Lines**, **Release** buttons. Counter field with the default.
- Counting / Recount, for the counter: **Download Sheet**, **Upload Count**,
  **Open on phone** (link to the tile), **Submit Count**.
- Submitted, for the manager: **Variance Report**, **Request Recount** (dialog
  with lines, and a "tick all with variance" option), **Close Off**.
- All open statuses, for the manager: **Cancel** (asks for a reason).
- Indicator colours: Draft grey, Counting / Recount orange, Submitted blue,
  Closed green, Cancelled red.

**Stock Count Variance** (Script Report, Stock Manager only):

- Filter: Stock Count (required), "Only variances" (default on).
- Columns: compartment, item, group, UOM, system qty, counted qty, variance qty,
  valuation rate, variance value, rounds counted, earlier counts (from
  history), decision, reason.
- Totals: lines, lines with variance, net and absolute variance value.
- The manager sets decisions and reasons in the Stock Count form grid (the
  manager's view of `items`). The report is for reading and export.

## 9. Install and migrate

In `install.py` `after_install` (it also runs after migrate):

- Create the default Stock Count Reason records if they are missing.
- Add the custom field `Stock Reconciliation.stock_count`.
- Add a **Stock Count** tile to the Stock Manager home page (nest_home), if nest_home is installed. See section 14.

## 10. Files

```
nest_construction_handover/
  counts/
    api.py          # whitelisted methods (manager, counter), permission hooks, warehouse search
    places.py       # which warehouses a count covers; the freeze and its doc_events hook
    lines.py        # CountLines: lines from the Bins, applying counts (all or nothing)
    close.py        # close-off checks and the draft Stock Reconciliation
    sheet.py        # Excel download and upload
    notify.py       # in-app (bell) notifications
  construction_handover/doctype/
    stock_count/          (json, py, js, list js, test_stock_count.py)
    stock_count_item/     (json, py)
    stock_count_entry/    (json, py)
    stock_count_reason/   (json, py)
  construction_handover/report/stock_count_variance/   (json, py, js)
  construction_handover/doctype/stock_handover_docket/stock_handover_docket.py   # freeze on new dockets
  construction_handover/page/van_site_stock/van_site_stock.js   # Stock count tile and route
  public/js/nch_count.bundle.js                   # the phone count screens
  public/js/nch_home.bundle.js                    # legend under the Stock Count home tile
  public/css/van_site_stock.css                   # count screen styles
  field.py                                        # bootstrap returns "counts" for the tile
  hooks.py                                        # doc_events, permission hooks, bundles
  install.py                                      # reasons, custom fields, home tile
```

## 11. Build order

1. DocTypes, the reason master, permissions and the install changes. Run
   `bench --site comstruct.localhost migrate`.
2. Manager flow on the desk: load lines, release with snapshot, cancel.
3. Freeze: the helper, the `doc_events` hook, and the checks in `field.py`.
4. Counter API: `lines`, `save_counts`, `submit_count`, notifications.
5. Excel download and upload.
6. Phone tile and count screen in Van & Site Stock.
7. Variance report, recount, decisions, close-off and the draft Stock
   Reconciliation.
8. Tests (section 12) and a run-through on `comstruct.localhost` with one Main
   Store count and one van count.

## 12. Tests

`test_stock_count.py`, with fixtures for a warehouse, a van group with
compartments, a Stock Manager and a Stock User:

- `load_lines` takes every Bin. A van takes all compartments.
- Release snapshots the qty. A second open count on the same warehouse is
  refused.
- A frozen warehouse refuses a Stock Entry and a docket `send`. Cancel and
  close-off lift the freeze.
- The counter API never returns `system_qty` or variance fields. Another
  Stock User cannot read or save the count.
- `save_counts` with the same client key twice saves once. An added line in a
  van needs a compartment.
- Submit is refused while lines are not counted.
- A recount shows only the ticked lines, and history keeps both rounds.
- Close-off is refused when a variance line has no decision or reason.
- Close-off makes a draft (docstatus 0) Stock Reconciliation with only the
  "Adjust to count" lines. Its purpose is not "Opening Stock", and its
  `stock_count` link is set.
- Excel round trip: download, fill in, upload gives the same counts. A bad row
  saves nothing.

## 13. Later (out of scope)

- Submitting the Stock Reconciliation and checking the Sage journal that
  `erpnext_sbca` posts (accounts and the difference account).
- Picking items or item groups by hand, and partial (cycle) counts.
- Counting more than one warehouse in one count.
- Email notifications and variance tolerances.

## 14. As built

The build follows sections 2 to 12, with these differences:

- **Code layout.** The server code is in the `counts/` package (section 10),
  not one `stock_count.py` module. This keeps each file small.
- **Release reloads the lines.** **Load Lines** in Draft is a preview.
  **Release** always reads the Bins again, under a row lock, and takes the
  snapshot from them. Every item in the warehouse is on the count, so there is
  nothing to edit by hand in Draft.
- **Empty warehouses.** A warehouse with no Bins can be released. The counter
  adds what they find.
- **Serial and batch items** are left off the lines, not refused. There are
  none on the site today.
- **No client key on `save_counts`.** Saving is idempotent: a line gets the
  last quantity sent, and an added item matches an existing line on item and
  warehouse. A retry from the phone cannot save twice.
- **Where a count came from.** Each line keeps `count_source` (Phone, Excel,
  Desk), and the history copies it.
- **Excel upload.** The counter may only read the count, so the sheet is
  uploaded as their own private file, not attached to the count. The server
  checks the owner, reads the file and deletes it.
- **Freeze.** It also runs on `before_cancel`. Cancelling a stock document
  moves stock too.
- **Warehouse picker.** The form offers only warehouses that can be counted:
  leaves that are not van compartments, and whole vans
  (`counts.api.warehouse_query`).
- **Notifications** are Notification Log entries of type Alert. Frappe never
  emails that type.
- **Variance report** has no total row. The summary cards show the totals.
- **Phone screen.** The count screens are a separate bundle mixed into the
  page's `ChStock` class. The page hands in its helpers, because a desk page's
  top-level names are not global. Typed counts are kept in `localStorage`
  until the server has them, and are sent again when the signal comes back.
- **Stock Manager home tile.** Added after the first build. Install and migrate
  make a **Stock Count** tile (`NCH-TILE-STOCK-COUNT`, opens a new count) once,
  and add it to every nest_home layout for the Stock Manager role. An admin who
  moves, renames or removes it keeps that. It is skipped when nest_home is not
  installed.
- **Status badges on the tile.** The tile's count method,
  `counts.api.tile_counts`, returns one badge per open status: Draft (gray),
  Counting (orange), Recount (purple), Submitted (blue). nest_home draws them.
  Only Stock Managers get badges.
- **Legend.** nest_home has no legend for badges, so this app draws one under
  the tile name (`public/js/nch_home.bundle.js`). It copies the colour and name
  of each badge on screen, so the colours are set only in `tile_counts`. It
  depends on nest_home's tile markup (`.nh-tile[data-count]`, `.nh-pill`).
- **Recount is purple** in the list and the form, to tell it apart from
  Counting. It was orange in the plan.

### Run the tests

```sh
bench --site comstruct.localhost set-config allow_tests true
bench --site comstruct.localhost run-tests --doctype "Stock Count"
```

21 tests. They make their own warehouses, items and users, and roll back
after each test.
