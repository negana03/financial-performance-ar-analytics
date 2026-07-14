# Financial Performance & Accounts Receivable Analytics

**A SQL + Power BI analytics project that helps a finance team answer the questions that actually drive collections and sales decisions: who generates real profit, where is overdue risk concentrated, and which sales reps need support with their collections process.**

Designed and developed an end-to-end Business Intelligence solution, from relational database modelling and analytical SQL to a Power BI semantic model and an executive reporting dashboard focused on financial performance and accounts receivable.

## The business problem

An invoice sitting unpaid for 90+ days is money the business has already earned but doesn't actually have. Most portfolio projects treat billing data as a table to query; this one treats it as what it really is for a finance team: a risk management problem. The dataset (3 years, 60 customers, 4,200 invoices, 10 sales reps) was generated with realistic business rules, not random noise, specifically so that these questions have real, non-trivial answers:

- Which customers generate the most **profit**, not just the most revenue?
- Which **regions** sell the most, and where is overdue risk concentrated?
- Which **sales reps** are collecting worst, and by how much?
- How is monthly revenue evolving, year over year?
- What percentage of invoices become overdue each month, and how old is that debt?

## Key findings

| Finding | Detail |
|---|---|
| **Collections performance varies enormously by rep** | Overdue rate ranges from **8.9%** (best rep) to **25.5%** (worst rep): a 3x difference that a flat, company-wide "overdue rate" KPI would completely hide |
| **Revenue and collection risk don't move together by region** | The Basque Country generates the most revenue (€32.6M) but Andalusia has the highest overdue rate (23.3%) despite lower revenue: a region can look "healthy" on revenue alone and still be a collections problem |
| **Enterprise customers pay slower in absolute days, but default far less** | DSO is 38.1 days for Enterprise vs. 28.8 for SMB, driven by longer contractual payment terms (60 vs. 30 days), not worse behavior: SMBs default far more often |
| **Debt is concentrated in old invoices, not recent ones** | Of the ~€21M outstanding, **€12.8M** is over 90 days overdue, so collections effort should focus there, not on the invoices that just became due |
| **Margin ranking ≠ revenue ranking** | The top customer by revenue is not the top customer by margin: some high-volume accounts carry heavier discounts that erode their real profitability |

## Repository structure

```
ar-analytics/
├── sql/
│   ├── 01_schema.sql               # Relational schema (3NF), with indexes
│   └── 02_analytical_queries.sql   # 7 queries using CTEs and window functions
├── data/
│   ├── generate_data.py            # Synthetic data generation with real business rules
│   └── export_star_schema.py       # Exports the normalized model into a star schema
├── export/
│   ├── Dim_Customer.csv, Dim_SalesRep.csv, Dim_Product.csv,
│   │   Dim_Date.csv, Dim_PaymentMethod.csv
│   ├── Fact_InvoiceLines.csv, Fact_Payments.csv
│   ├── star_schema_diagram.png
│   ├── dax_measures.md              # DAX measures ready to paste into Power BI
│   └── power_bi_build_guide.md      # Step-by-step guide: pages, drill-through, bookmarks
├── tests/
│   └── test_data_quality.py         # 11 automated data integrity checks (pytest)
└── README.md
```

## Data model

**Source layer (3NF):** `Customers`, `SalesReps`, `Suppliers`, `Products`, `Invoices`, `InvoiceLines`, `Payments`, `PaymentMethods`. Normalized, with foreign keys and indexes on the most frequently queried columns.

**Analytics layer (star schema for Power BI):** two fact tables sharing conformed dimensions: `Fact_InvoiceLines` (grain: invoice line, for sales and margin analysis) and `Fact_Payments` (grain: payment, for collections and DSO analysis), related to `Dim_Customer`, `Dim_SalesRep`, `Dim_Product`, `Dim_Date` and `Dim_PaymentMethod`.

![Star schema](export/star_schema_diagram.png)

## Featured SQL queries

`sql/02_analytical_queries.sql` includes:

- **Top customers by margin** (not revenue) using `RANK()`.
- **Monthly year-over-year growth** using `LAG()` against the same month last year, which avoids confusing seasonality with real growth.
- **Revenue and overdue rate by region**.
- **Sales rep performance** (overdue rate and DSO per rep): the query behind the "who collects worst" finding.
- **DSO by customer segment**.
- **Accounts receivable aging**, using chained CTEs to cleanly separate "compute outstanding balance" from "classify by age".
- **Overdue rate by customer sector**.

All queries use CTEs instead of nested subqueries, and none uses `SELECT *`.

## Data quality

The synthetic data is validated with an automated pytest suite (`tests/test_data_quality.py`, 11 checks): referential integrity across all tables, no negative amounts, payments never predating their invoice, invoices marked "Paid" always having at least one payment recorded, and a regression guard confirming that rep-level overdue rates show a genuine spread rather than flat noise.

```bash
pytest tests/test_data_quality.py -v
# 11 passed
```

## Preview

| Revenue trend | AR Aging | Rep performance | Revenue by region |
|---|---|---|---|
| ![Trend](export/preview_revenue_trend.png) | ![Aging](export/preview_aging.png) | ![Reps](export/preview_rep_performance.png) | ![Regions](export/preview_regional_revenue.png) |

*(These charts are a data-validation preview generated directly from SQL/Python; the actual interactive report is built in Power BI following `export/power_bi_build_guide.md`.)*

## Power BI report structure

1. **Executive Dashboard**: KPI cards (revenue, margin, outstanding amount, overdue rate, DSO) and the monthly revenue trend.
2. **Sales Analysis**: YoY comparison, revenue by product category and region.
3. **Accounts Receivable**: aging chart, DSO/overdue KPIs, and the sales rep performance ranking.
4. **Customer Detail**: drill-through page showing a single customer's full invoice history, payments, and margin.

Full build instructions, including bookmarks and custom tooltips, are in `export/power_bi_build_guide.md`.

## How to reproduce

```bash
pip install faker pandas pytest

cd data
python generate_data.py          # generates ar_analytics.db (SQLite)
python export_star_schema.py     # exports the star schema to export/*.csv

cd ../tests
pytest test_data_quality.py -v   # validates data integrity
```

Then follow `export/power_bi_build_guide.md` to import the CSVs into Power BI, build the relationships, paste the measures from `export/dax_measures.md`, and build the 4 report pages.

## Tech stack

· `SQL` (SQLite: CTEs, window functions, aggregations) 
· `Python` (pandas, Faker: data generation and transformation) 
· `pytest` (automated data quality checks) 
· `Power BI` (star schema, DAX, drill-through, bookmarks, custom tooltips)

## A note on the data

The dataset is **synthetic but rule-based, not random**: payment terms vary by customer segment (30/45/60 days), collection behaviour depends on both segment and the individual diligence of the assigned sales rep, and revenue has real seasonality (busier at fiscal year-end, quieter in August). This was done deliberately so the analytical queries and KPIs have genuine patterns to uncover, rather than meaningless noise, and so that findings like the sales rep performance spread are real, reproducible signals in the data, not narrative dressing.

## Project developed as part of my Data Science portfolio.
