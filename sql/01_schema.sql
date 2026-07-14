-- =============================================================================
-- Schema: Financial Performance & Accounts Receivable Analytics
-- Domain: customers, sales reps, suppliers, invoices, invoice lines, payments.
-- Normalized to 3NF. Designed as the source layer for a star schema model
-- in Power BI (see export/ and power_bi_build_guide.md).
-- =============================================================================

PRAGMA foreign_keys = ON;

-- -----------------------------------------------------------------------------
-- Customers
-- -----------------------------------------------------------------------------
CREATE TABLE Customers (
    customer_id     INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    sector          TEXT NOT NULL,        -- e.g. Retail, Manufacturing, Technology...
    segment         TEXT NOT NULL,        -- SMB, Mid-Market, Enterprise
    country         TEXT NOT NULL,
    city            TEXT NOT NULL,
    signup_date     DATE NOT NULL
);

-- -----------------------------------------------------------------------------
-- Sales Representatives
-- -----------------------------------------------------------------------------
CREATE TABLE SalesReps (
    rep_id          INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    region          TEXT NOT NULL         -- Madrid, Catalonia, Andalusia, Valencia, Basque Country
);

-- -----------------------------------------------------------------------------
-- Suppliers
-- -----------------------------------------------------------------------------
CREATE TABLE Suppliers (
    supplier_id     INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    category        TEXT NOT NULL,        -- Raw materials, Professional services, Logistics...
    country         TEXT NOT NULL
);

-- -----------------------------------------------------------------------------
-- Products / Services
-- -----------------------------------------------------------------------------
CREATE TABLE Products (
    product_id      INTEGER PRIMARY KEY,
    name            TEXT NOT NULL,
    category        TEXT NOT NULL,
    supplier_id     INTEGER NOT NULL REFERENCES Suppliers(supplier_id),
    unit_cost       REAL NOT NULL,
    unit_price      REAL NOT NULL
);

-- -----------------------------------------------------------------------------
-- Payment methods
-- -----------------------------------------------------------------------------
CREATE TABLE PaymentMethods (
    payment_method_id INTEGER PRIMARY KEY,
    name              TEXT NOT NULL       -- Bank transfer, Direct debit, Card...
);

-- -----------------------------------------------------------------------------
-- Invoices (header)
-- -----------------------------------------------------------------------------
CREATE TABLE Invoices (
    invoice_id      INTEGER PRIMARY KEY,
    customer_id     INTEGER NOT NULL REFERENCES Customers(customer_id),
    rep_id          INTEGER NOT NULL REFERENCES SalesReps(rep_id),
    issue_date      DATE NOT NULL,
    due_date        DATE NOT NULL,
    payment_method_id INTEGER NOT NULL REFERENCES PaymentMethods(payment_method_id),
    status          TEXT NOT NULL CHECK (status IN ('Paid','Open','Overdue'))
);

-- -----------------------------------------------------------------------------
-- Invoice lines (detail)
-- -----------------------------------------------------------------------------
CREATE TABLE InvoiceLines (
    line_id         INTEGER PRIMARY KEY,
    invoice_id      INTEGER NOT NULL REFERENCES Invoices(invoice_id),
    product_id      INTEGER NOT NULL REFERENCES Products(product_id),
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    unit_price      REAL NOT NULL,        -- price applied at the time of sale
    discount_pct    REAL NOT NULL DEFAULT 0
);

-- -----------------------------------------------------------------------------
-- Payments (an invoice may have several partial payments)
-- -----------------------------------------------------------------------------
CREATE TABLE Payments (
    payment_id      INTEGER PRIMARY KEY,
    invoice_id      INTEGER NOT NULL REFERENCES Invoices(invoice_id),
    payment_date    DATE NOT NULL,
    amount          REAL NOT NULL CHECK (amount > 0)
);

-- -----------------------------------------------------------------------------
-- Indexes for the most frequent analytical queries
-- -----------------------------------------------------------------------------
CREATE INDEX idx_invoices_customer   ON Invoices(customer_id);
CREATE INDEX idx_invoices_rep        ON Invoices(rep_id);
CREATE INDEX idx_invoices_date       ON Invoices(issue_date);
CREATE INDEX idx_lines_invoice       ON InvoiceLines(invoice_id);
CREATE INDEX idx_lines_product       ON InvoiceLines(product_id);
CREATE INDEX idx_payments_invoice    ON Payments(invoice_id);
CREATE INDEX idx_products_supplier   ON Products(supplier_id);
