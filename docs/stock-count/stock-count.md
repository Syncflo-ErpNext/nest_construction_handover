# Stock Count

A Stock Count records what is physically in one warehouse or one van. Then it compares the count with the system quantity and makes a draft Stock Reconciliation for the differences.

Three people take part:

- **The Stock Manager** creates the count, releases it to a counter, checks the variances, asks for recounts and closes the count.
- **The counter** is a Stock User, normally the user assigned to the warehouse. The counter counts on the phone screen or in an Excel sheet.
- **Sage** gets the adjustment only when someone submits the draft Stock Reconciliation. This part comes later.

The design decisions and the build notes are in [plan.md](plan.md).

## Guide

### Test accounts

Site: http://comstruct.localhost:8010

| Flow | User | Password | Roles |
|---|---|---|---|
| Manager (create, release, review, recount, close) | `stock.manager@example.com` | `StockCount-2026!` | Stock Manager, Stock User |
| Counter (phone and Excel) | `stock.counter@example.com` | `StockCount-2026!` | Stock User |
| Setup (reasons, users) | `Administrator` | `frappeadmin` | System Manager |

The counter is the assigned user of **VAN26 Store - CSA**. Use this warehouse to test. The example count **SC-2026-00002** went through every step below and is now Closed.

Most screenshots show SC-2026-00002. The home tile, the count list and the Recount screenshots (steps 5 and 6) show short-lived demo counts on other stores, so that every status is visible.

Use a separate browser profile, or a private window, for each user.

### 1. Create the count (manager)

> **Log in:** http://comstruct.localhost:8010 · user `stock.manager@example.com` · password `StockCount-2026!`

1. Log in as `stock.manager@example.com` with the password `StockCount-2026!`.
2. On the home page, click the **Stock Count** tile. You can also open **Construction Handover → Stock Count** and click **+ Add Stock Count**.

![Stock Count tile](screenshots/00-manager-home-tile.png)

The badges on the tile show how many counts are open in each status. The legend under the tile name gives the colour of each status:

| Colour | Status | Who acts next |
|---|---|---|
| Gray | Draft | You: release it |
| Orange | Counting | The counter |
| Purple | Recount | The counter |
| Blue | Submitted | You: review and close it |

A faded badge means 0. The badges update when the page loads and every 2 minutes. Only Stock Managers see them.

3. In **Warehouse**, select a store or a whole van. You cannot select one van compartment.
4. Check **Counter**. The system fills it when the warehouse has exactly one assigned user. If it is empty, select a Stock User.
5. Click **Save**.

![New count](screenshots/01-new-count.png)

6. Optional: click **Load Lines** to see the lines before you release. Release loads the lines again in any case.

![Lines loaded](screenshots/02-lines-loaded.png)

### 2. Release the count (manager)

> **Log in:** http://comstruct.localhost:8010 · user `stock.manager@example.com` · password `StockCount-2026!`

1. Click **Release to Counter**.
2. Read the message and click **Yes**.

![Release confirm](screenshots/03-release-confirm.png)

At release, the system does these things:

- It records the system quantity of each line.
- It freezes the warehouse. No Stock Entry, Delivery Note, Purchase Receipt, stock invoice, Stock Reconciliation or Handover Docket can move stock in or out until the count is Closed or Cancelled.
- It sends a notification to the counter.

Release fails if an open Handover Docket uses the warehouse, or if another open count covers it.

![Counting](screenshots/04-counting.png)

### 3. Count on the phone (counter)

> **Log in:** http://comstruct.localhost:8010 · user `stock.counter@example.com` · password `StockCount-2026!`

1. Log in as `stock.counter@example.com` with the password `StockCount-2026!` on a phone.
2. Open **Van & Site Stock**. A **Stock count** tile shows the warehouse that is waiting.

![Phone home](screenshots/05-phone-home.png)

3. Tap the tile. The lines show grouped by item group. The system quantity does not show (blind count).

![Phone count](screenshots/06-phone-count.png)

4. Type the quantity you count for each line. Type `0` for an item that is not there.
5. To find a line, scan the barcode or type in the search box.
6. If you find an item that is not on the list, tap **Add an item that is not listed**.
7. Tap **Save** to send your counts. You can stop and continue later.

![Counting on the phone](screenshots/07-phone-counting.png)

The phone keeps your counts if the signal drops. It sends them when the signal comes back.

8. When all lines have a count, tap **Submit count** and then **Yes**.

![Submit confirm](screenshots/08-phone-submit-confirm.png)
![Submitted](screenshots/09-phone-submitted.png)

The Stock Managers get a notification.

### 4. Review the variances (manager)

> **Log in:** http://comstruct.localhost:8010 · user `stock.manager@example.com` · password `StockCount-2026!`

1. Open the count. The status is **Submitted**.

![Submitted count](screenshots/10-submitted.png)

2. Click **Variance Report**. The report shows each line with a difference, sorted by value. The cards at the top show the totals.

![Variance report](screenshots/11-variance-report.png)

You can also open the report from **Reports → Stock Count Variance**. Clear **Only variances** to see all lines.

### 5. Ask for a recount (manager)

> **Log in:** http://comstruct.localhost:8010 · user `stock.manager@example.com` · password `StockCount-2026!`

1. Click **Request Recount**.
2. Select the lines to count again. Clear **All lines with a variance** to select single lines.
3. Click **Send for Recount**.

![Recount dialog](screenshots/12-recount-dialog.png)

The status changes to **Recount** and the round goes up by 1. The counter sees only the selected lines, with no earlier count. The earlier counts stay in the history. You can ask for a recount as many times as necessary.

![Recount](screenshots/13-recount.png)

### 6. Count in Excel (counter)

> **Log in:** http://comstruct.localhost:8010 · user `stock.counter@example.com` · password `StockCount-2026!`

Use this on a desktop instead of the phone. It works for the first count and for a recount.

1. Log in as `stock.counter@example.com` with the password `StockCount-2026!`.
2. Open **Stock Count**. You see only your own counts.

![Counter list](screenshots/14-counter-list.png)

3. Open the count and click **Excel → Download Sheet**.

![Excel menu](screenshots/15-counter-excel-menu.png)

4. Open the sheet. Type the quantity in the **Counted Qty** column. The other columns are locked.
5. If you find an item that is not listed, add it in a blank row at the bottom. Type the **Item Code**, the **Compartment** (vans only) and the **Counted Qty**.
6. Save the sheet.
7. In the count, click **Excel → Upload Count**, select the file and click **Upload**.

![Upload](screenshots/16-counter-upload.png)

The system reads the file, saves the counts and deletes the file. If one row has an error, it saves no rows and shows the errors.

![Uploaded](screenshots/17-counter-uploaded.png)

8. Click **Submit Count** and then **Yes**.

A sheet from an earlier round does not upload. Download a new sheet for each round.

### 7. Set decisions and close off (manager)

> **Log in:** http://comstruct.localhost:8010 · user `stock.manager@example.com` · password `StockCount-2026!`

1. Open the notification, or open the count. The status is **Submitted**.

![Notification](screenshots/18-manager-notification.png)

2. For each line with a variance, click the edit icon on the row.
3. In **Decision**, select one of these:
   - **Adjust to count**: the stock changes to the counted quantity.
   - **Keep system qty**: the stock does not change.
4. In **Reason**, select a reason. Optional: type a **Reason Note**.

![Line decision](screenshots/19-line-decision.png)

5. Click **Save**.

![Decisions set](screenshots/20-decisions-set.png)

6. Click **Close Off** and then **Yes**.

![Close confirm](screenshots/21-close-confirm.png)

The status changes to **Closed** and the warehouse is not frozen any more. The **Stock Reconciliation** field links to the new draft.

![Closed](screenshots/22-closed.png)

The counter cannot close their own count. Close Off fails if a line with a variance has no decision or no reason.

### 8. Check the draft Stock Reconciliation (manager)

> **Log in:** http://comstruct.localhost:8010 · user `stock.manager@example.com` · password `StockCount-2026!`

The draft has one row for each **Adjust to count** line. Each row has the reason and the note. The posting date is the close-off time.

![Draft reconciliation](screenshots/23-draft-reconciliation.png)

The draft is not submitted. Nothing goes to Sage until somebody submits it.

At close-off, ERPNext shows a warning for each item with a zero valuation rate. Set a valuation rate on those rows before you submit the draft.

### Cancel a count (manager)

> **Log in:** http://comstruct.localhost:8010 · user `stock.manager@example.com` · password `StockCount-2026!`

A manager can cancel a count at any status before Closed.

1. Click **Cancel Count**.
2. Type the reason and confirm.

The warehouse is not frozen any more. No Stock Reconciliation is made.

### Reasons (manager or System Manager)

> **Log in:** http://comstruct.localhost:8010 · user `Administrator` · password `frappeadmin`, or the manager account above

Open **Stock Count Reason** to add, change or disable a reason. A disabled reason does not show in the list.

![Reasons](screenshots/24-reasons.png)

## Statuses

![Count list](screenshots/25-count-list.png)

The list and the form show each status in a colour. The badges on the home tile use the same colours.

| Status | Colour | Meaning | Who acts next | Badge on the home tile |
|---|---|---|---|---|
| Draft | Gray | Created, not released | Manager | Yes |
| Counting | Orange | Released, warehouse frozen | Counter | Yes |
| Recount | Purple | Selected lines sent back | Counter | Yes |
| Submitted | Blue | All lines counted | Manager | Yes |
| Closed | Green | Draft Stock Reconciliation made, warehouse free | — | No |
| Cancelled | Red | Stopped with a reason, warehouse free | — | No |

## Rules

- One count covers one warehouse or one whole van with its four compartments.
- Every item with a stock record in the warehouse goes on the count. Serial and batch items do not go on the count.
- The counter never sees the system quantity or the variance.
- Every difference is a variance. There is no tolerance.
- The status changes only through the buttons. A manager can edit only the decision, reason and note fields, and only when the status is Submitted.
- Notifications show in the bell only. They do not send email.

## Tests

```sh
bench --site comstruct.localhost run-tests --doctype "Stock Count"
```
