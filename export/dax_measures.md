# DAX Measures — Financial Performance & Accounts Receivable Analytics

All measures assume the fact tables (`Fact_InvoiceLines`, `Fact_Payments`)
are related to the dimension tables (`Dim_Customer`, `Dim_SalesRep`,
`Dim_Product`, `Dim_Date`, `Dim_PaymentMethod`) as shown in
`star_schema_diagram.png`, and that `Dim_Date[date]` is marked as a
**Date table** in Power BI (Table tools → Mark as date table).

Create a standalone table called `_Measures` (Modeling → New table, blank)
and paste every measure there instead of leaving them scattered across the
fact tables — this is a small habit that signals a well-organized model to
anyone reviewing it.

---

## Revenue & margin

```dax
Total Revenue = SUM(Fact_InvoiceLines[line_amount])
```

```dax
Total Margin = SUM(Fact_InvoiceLines[line_margin])
```

```dax
Margin % =
DIVIDE([Total Margin], [Total Revenue], 0)
```

```dax
Revenue YTD =
TOTALYTD([Total Revenue], Dim_Date[date])
```

```dax
Revenue Prior Year =
CALCULATE([Total Revenue], SAMEPERIODLASTYEAR(Dim_Date[date]))
```

```dax
YoY Growth % =
DIVIDE([Total Revenue] - [Revenue Prior Year], [Revenue Prior Year], 0)
```

---

## Accounts receivable (aging & overdue rate)

> These measures combine `Fact_InvoiceLines` (billed amount) and
> `Fact_Payments` (collected amount), both filterable by the same
> reference date (see `Reference Date` below).

```dax
Amount Collected =
SUM(Fact_Payments[amount])
```

```dax
Outstanding Amount =
[Total Revenue] - [Amount Collected]
```

```dax
Reference Date = DATE(2024,12,31)
-- Replace with TODAY() if you keep refreshing the dataset going forward.
```

```dax
Avg Days Overdue =
AVERAGEX(
    FILTER(Fact_InvoiceLines, Fact_InvoiceLines[invoice_status] = "Overdue"),
    [Reference Date] - RELATED(Dim_Date[date])
)
```

```dax
Overdue Rate % =
VAR OverdueInvoices =
    CALCULATE(
        DISTINCTCOUNT(Fact_InvoiceLines[invoice_id]),
        Fact_InvoiceLines[invoice_status] = "Overdue"
    )
VAR TotalInvoices = DISTINCTCOUNT(Fact_InvoiceLines[invoice_id])
RETURN DIVIDE(OverdueInvoices, TotalInvoices, 0)
```

---

## DSO (Days Sales Outstanding)

```dax
DSO (days) =
AVERAGEX(
    FILTER(Fact_Payments, NOT ISBLANK(Fact_Payments[days_to_payment])),
    Fact_Payments[days_to_payment]
)
```

> `days_to_payment` is precomputed in `Fact_Payments.csv` (difference
> between issue date and payment date), so this measure is a simple
> average by design — the heavy lifting stays in the ETL (Python), and
> Power BI only aggregates, which is what it does best.

---

## Sales rep performance (the "who collects worst" analysis)

```dax
Rep Overdue Rate % =
VAR OverdueInvoices =
    CALCULATE(
        DISTINCTCOUNT(Fact_InvoiceLines[invoice_id]),
        Fact_InvoiceLines[invoice_status] = "Overdue"
    )
VAR TotalInvoices = DISTINCTCOUNT(Fact_InvoiceLines[invoice_id])
RETURN DIVIDE(OverdueInvoices, TotalInvoices, 0)
-- Same formula as "Overdue Rate %", but placed here for clarity when
-- building the Sales Rep visuals — put it on a matrix with Dim_SalesRep[rep_name]
-- on rows to rank reps.
```

```dax
Rep Rank by Overdue Rate =
RANKX(ALL(Dim_SalesRep[rep_name]), [Rep Overdue Rate %], , ASC)
```

---

## KPI cards (formatted text)

```dax
KPI Revenue YTD (text) =
"€ " & FORMAT([Revenue YTD] / 1000000, "#,##0.0") & "M"
```

```dax
KPI YoY Growth (text) =
FORMAT([YoY Growth %], "+0.0%;-0.0%")
```

```dax
KPI Overdue Rate (text) =
FORMAT([Overdue Rate %], "0.0%")
```
