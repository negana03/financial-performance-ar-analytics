# Power BI Build Guide

This assumes you have Power BI Desktop installed and the CSV files from
`export/` at hand (`Dim_Customer`, `Dim_SalesRep`, `Dim_Product`, `Dim_Date`,
`Dim_PaymentMethod`, `Fact_InvoiceLines`, `Fact_Payments`).

## 1. Import the data

Home → Get Data → Folder → select `export/` → Transform Data, and load all
7 CSVs. In Power Query, check that:
- Date columns are detected as *Date* type (not text).
- `discount_pct`, `line_amount`, `line_margin`, `line_cost` are *Decimal Number*.
- `is_weekend` is *True/False*.

## 2. Model relationships

Build the relationships as shown in `star_schema_diagram.png`:

| From | To | Cardinality |
|---|---|---|
| `Fact_InvoiceLines[customer_id]` | `Dim_Customer[customer_id]` | Many to one |
| `Fact_InvoiceLines[rep_id]` | `Dim_SalesRep[rep_id]` | Many to one |
| `Fact_InvoiceLines[product_id]` | `Dim_Product[product_id]` | Many to one |
| `Fact_InvoiceLines[issue_date]` | `Dim_Date[date]` | Many to one |
| `Fact_InvoiceLines[payment_method_id]` | `Dim_PaymentMethod[payment_method_id]` | Many to one |
| `Fact_Payments[customer_id]` | `Dim_Customer[customer_id]` | Many to one |
| `Fact_Payments[rep_id]` | `Dim_SalesRep[rep_id]` | Many to one |
| `Fact_Payments[payment_date]` | `Dim_Date[date]` | Many to one |

Mark `Dim_Date` as a date table (right-click → Mark as date table → column
`date`). This enables the time intelligence functions (`TOTALYTD`,
`SAMEPERIODLASTYEAR`) used in `dax_measures.md`.

## 3. Measures

Create the `_Measures` table (Modeling → New table, no rows) and paste all
the formulas from `dax_measures.md` there.

## 4. Report pages

### Page 1 — Executive Dashboard
- KPI cards: `Total Revenue`, `Total Margin`, `Margin %`, `Outstanding Amount`, `Overdue Rate %`, `DSO (days)`.
- Line chart: monthly revenue (`Dim_Date[year_month]` on the X axis, `Total Revenue` as values).
- Bar chart: revenue by customer segment.
- A year slicer (`Dim_Date[year]`) at the top, synced across all pages (View → Sync slicers).

### Page 2 — Sales Analysis
- Line chart with two series: `Total Revenue` and `Revenue Prior Year`, to visually compare both years.
- Stacked column chart: revenue by product category and month.
- Bar chart: revenue by region (`Dim_SalesRep[region]`) — this is the "which regions sell the most" view.
- Table: `Total Revenue`, `Total Margin`, `Margin %` by customer sector.

### Page 3 — Accounts Receivable
This is where the project differentiates itself:
- Column chart: `Outstanding Amount` by age bucket (replicate the logic from
  the SQL query `6_aging` as a calculated table, or import it directly as an
  extra reference table).
- KPI cards: `DSO (days)`, `Overdue Rate %`.
- **Sales rep performance table**: a matrix with `Dim_SalesRep[rep_name]` on
  rows, `Rep Overdue Rate %` and `DSO (days)` as values, sorted descending —
  this makes it immediately obvious which reps need support with their
  collections process ("which reps collect worst").
- Bar chart: `Overdue Rate %` by customer sector.

### Page 4 — Customer Detail (drill-through)
- Create a hidden page "Customer Detail" with `Dim_Customer[customer_id]` as
  the drill-through field.
- On the customer table from Page 2 or 3, right-click a customer → Drill
  through → Customer Detail, and it opens a view with that customer's full
  invoice history, payment history, margin, and any late payments.
- Include: a table of invoices with issue date, due date, status and amount;
  a card with total lifetime revenue and margin for that customer; a small
  line chart of that customer's billing over time.

## 5. Bookmarks

On the Executive Dashboard page, create two bookmarks (View → Bookmarks → Add):
- **"Revenue View"**: shows the revenue/margin visuals.
- **"Collections View"**: hides the revenue visuals and shows the DSO/overdue
  visuals instead, reusing the same page space (toggle visual visibility
  using the Selection pane).

Add two button-shaped text elements ("View Revenue" / "View Collections")
linked to each bookmark — a small interactivity detail that few junior
projects include, and one that stands out a lot in a live demo.

## 6. Custom tooltips

Create a small hidden page ("Customer Tooltip") with a card showing
`Total Revenue` and `Margin %` filtered by customer. Set its page type to
*Tooltip* (Page formatting → Page information → Tooltip) and assign it to
the Top Customers visual, so hovering over a customer shows their detail
without needing to click through.

## 7. Before the interview

Have a 2-minute walkthrough ready: Executive Dashboard → filter by year →
Sales Analysis → drill through to a specific customer from the customer
table → finish on Accounts Receivable explaining the aging and the rep
performance ranking. That walkthrough demonstrates live exactly what a BI
role like this one requires: turning historical and current data into
clear, actionable visual insights.
