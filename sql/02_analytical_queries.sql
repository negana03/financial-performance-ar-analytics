-- =============================================================================
-- Analytical queries — Financial Performance & Accounts Receivable Analytics
-- All queries use CTEs instead of nested subqueries to keep the logic
-- readable step by step, and avoid SELECT * in favour of explicit columns.
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1. Top 10 customers by margin generated (not just by revenue)
--    Relevant for account prioritization: a customer can generate high
--    revenue but low margin if they consistently buy discounted products.
-- -----------------------------------------------------------------------------
WITH invoice_totals AS (
    SELECT
        i.invoice_id,
        i.customer_id,
        SUM(l.quantity * l.unit_price * (1 - l.discount_pct / 100.0)) AS total_amount,
        SUM(l.quantity * (l.unit_price * (1 - l.discount_pct / 100.0) - p.unit_cost)) AS total_margin
    FROM Invoices i
    JOIN InvoiceLines l ON l.invoice_id = i.invoice_id
    JOIN Products p ON p.product_id = l.product_id
    GROUP BY i.invoice_id
)
SELECT
    c.name AS customer,
    c.segment,
    ROUND(SUM(t.total_amount), 2) AS total_revenue,
    ROUND(SUM(t.total_margin), 2) AS total_margin,
    ROUND(SUM(t.total_margin) / SUM(t.total_amount) * 100, 1) AS margin_pct,
    RANK() OVER (ORDER BY SUM(t.total_margin) DESC) AS margin_rank
FROM invoice_totals t
JOIN Customers c ON c.customer_id = t.customer_id
GROUP BY c.customer_id
ORDER BY total_margin DESC
LIMIT 10;


-- -----------------------------------------------------------------------------
-- 2. Monthly revenue evolution with year-over-year growth (LAG)
--    Compares each month with the same month last year, not the previous
--    month, to avoid confusing seasonality with real growth.
-- -----------------------------------------------------------------------------
WITH invoice_totals AS (
    SELECT
        i.invoice_id,
        strftime('%Y', i.issue_date) AS year,
        strftime('%m', i.issue_date) AS month,
        SUM(l.quantity * l.unit_price * (1 - l.discount_pct / 100.0)) AS total_amount
    FROM Invoices i
    JOIN InvoiceLines l ON l.invoice_id = i.invoice_id
    GROUP BY i.invoice_id
),
monthly_revenue AS (
    SELECT year, month, ROUND(SUM(total_amount), 2) AS revenue
    FROM invoice_totals
    GROUP BY year, month
)
SELECT
    year,
    month,
    revenue,
    LAG(revenue, 12) OVER (ORDER BY year, month) AS revenue_same_month_last_year,
    ROUND(
        (revenue - LAG(revenue, 12) OVER (ORDER BY year, month))
        / LAG(revenue, 12) OVER (ORDER BY year, month) * 100, 1
    ) AS yoy_growth_pct
FROM monthly_revenue
ORDER BY year, month;


-- -----------------------------------------------------------------------------
-- 3. Revenue and overdue rate by region (sales rep's region)
--    Answers "which regions sell the most" and "where is overdue risk
--    concentrated" in a single view.
-- -----------------------------------------------------------------------------
WITH invoice_totals AS (
    SELECT
        i.invoice_id,
        i.rep_id,
        i.status,
        SUM(l.quantity * l.unit_price * (1 - l.discount_pct / 100.0)) AS total_amount
    FROM Invoices i
    JOIN InvoiceLines l ON l.invoice_id = i.invoice_id
    GROUP BY i.invoice_id
)
SELECT
    r.region,
    COUNT(*) AS total_invoices,
    ROUND(SUM(t.total_amount), 2) AS total_revenue,
    ROUND(SUM(CASE WHEN t.status = 'Overdue' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS overdue_rate_pct
FROM invoice_totals t
JOIN SalesReps r ON r.rep_id = t.rep_id
GROUP BY r.region
ORDER BY total_revenue DESC;


-- -----------------------------------------------------------------------------
-- 4. Sales rep performance: DSO and overdue rate per rep
--    Answers "which reps collect worst" — ranked so it's obvious who needs
--    support with their collections process.
-- -----------------------------------------------------------------------------
WITH payment_per_invoice AS (
    SELECT invoice_id, MIN(payment_date) AS first_payment_date
    FROM Payments
    GROUP BY invoice_id
)
SELECT
    r.name AS sales_rep,
    r.region,
    COUNT(DISTINCT i.invoice_id) AS total_invoices,
    ROUND(SUM(CASE WHEN i.status = 'Overdue' THEN 1 ELSE 0 END) * 100.0
          / COUNT(DISTINCT i.invoice_id), 1) AS overdue_rate_pct,
    ROUND(AVG(julianday(pp.first_payment_date) - julianday(i.issue_date)), 1) AS avg_dso_days
FROM Invoices i
JOIN SalesReps r ON r.rep_id = i.rep_id
LEFT JOIN payment_per_invoice pp ON pp.invoice_id = i.invoice_id
GROUP BY r.rep_id
ORDER BY overdue_rate_pct DESC;


-- -----------------------------------------------------------------------------
-- 5. DSO (Days Sales Outstanding) by customer segment
--    Average number of days between invoice issue and first payment
--    received. Only considers invoices that have actually been paid.
-- -----------------------------------------------------------------------------
WITH payment_per_invoice AS (
    SELECT invoice_id, MIN(payment_date) AS first_payment_date
    FROM Payments
    GROUP BY invoice_id
)
SELECT
    c.segment,
    COUNT(*) AS paid_invoices,
    ROUND(AVG(julianday(pp.first_payment_date) - julianday(i.issue_date)), 1) AS dso_days
FROM Invoices i
JOIN payment_per_invoice pp ON pp.invoice_id = i.invoice_id
JOIN Customers c ON c.customer_id = i.customer_id
WHERE i.status = 'Paid'
GROUP BY c.segment
ORDER BY dso_days DESC;


-- -----------------------------------------------------------------------------
-- 6. Accounts receivable aging (outstanding balance by age bucket)
--    Classifies the outstanding amount into buckets by how many days overdue
--    it is — the classic view of a collections/aging report.
-- -----------------------------------------------------------------------------
WITH invoice_totals AS (
    SELECT
        i.invoice_id,
        i.customer_id,
        i.due_date,
        i.status,
        SUM(l.quantity * l.unit_price * (1 - l.discount_pct / 100.0)) AS total_amount
    FROM Invoices i
    JOIN InvoiceLines l ON l.invoice_id = i.invoice_id
    WHERE i.status IN ('Open', 'Overdue')
    GROUP BY i.invoice_id
),
partial_payments AS (
    SELECT invoice_id, SUM(amount) AS amount_paid
    FROM Payments
    GROUP BY invoice_id
),
outstanding AS (
    SELECT
        t.invoice_id,
        t.due_date,
        t.total_amount - COALESCE(p.amount_paid, 0) AS outstanding_amount,
        CAST(julianday('2024-12-31') - julianday(t.due_date) AS INTEGER) AS days_overdue
    FROM invoice_totals t
    LEFT JOIN partial_payments p ON p.invoice_id = t.invoice_id
    WHERE t.total_amount - COALESCE(p.amount_paid, 0) > 0
)
SELECT
    CASE
        WHEN days_overdue < 0  THEN '0. Not yet due'
        WHEN days_overdue <= 30 THEN '1. 1-30 days'
        WHEN days_overdue <= 60 THEN '2. 31-60 days'
        WHEN days_overdue <= 90 THEN '3. 61-90 days'
        ELSE '4. 90+ days'
    END AS age_bucket,
    COUNT(*) AS num_invoices,
    ROUND(SUM(outstanding_amount), 2) AS total_outstanding
FROM outstanding
GROUP BY age_bucket
ORDER BY age_bucket;


-- -----------------------------------------------------------------------------
-- 7. Overdue rate by customer sector
-- -----------------------------------------------------------------------------
SELECT
    c.sector,
    COUNT(*) AS total_invoices,
    SUM(CASE WHEN i.status = 'Overdue' THEN 1 ELSE 0 END) AS overdue_invoices,
    ROUND(SUM(CASE WHEN i.status = 'Overdue' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) AS overdue_rate_pct
FROM Invoices i
JOIN Customers c ON c.customer_id = i.customer_id
GROUP BY c.sector
ORDER BY overdue_rate_pct DESC;
