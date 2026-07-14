"""
Data quality tests for the AR Analytics dataset.

Run with:  pytest tests/test_data_quality.py -v
(from the project root, after generating ar_analytics.db in data/)
"""

import sqlite3
from pathlib import Path

import pytest

DB_PATH = Path(__file__).parent.parent / "data" / "ar_analytics.db"


@pytest.fixture(scope="module")
def conn():
    connection = sqlite3.connect(DB_PATH)
    yield connection
    connection.close()


def test_database_exists():
    assert DB_PATH.exists(), (
        "ar_analytics.db not found — run data/generate_data.py first"
    )


def test_no_orphan_invoice_lines(conn):
    orphans = conn.execute(
        "SELECT COUNT(*) FROM InvoiceLines "
        "WHERE invoice_id NOT IN (SELECT invoice_id FROM Invoices)"
    ).fetchone()[0]
    assert orphans == 0


def test_no_orphan_payments(conn):
    orphans = conn.execute(
        "SELECT COUNT(*) FROM Payments "
        "WHERE invoice_id NOT IN (SELECT invoice_id FROM Invoices)"
    ).fetchone()[0]
    assert orphans == 0


def test_no_orphan_invoices(conn):
    orphans = conn.execute(
        "SELECT COUNT(*) FROM Invoices "
        "WHERE customer_id NOT IN (SELECT customer_id FROM Customers) "
        "OR rep_id NOT IN (SELECT rep_id FROM SalesReps)"
    ).fetchone()[0]
    assert orphans == 0


def test_invoice_status_values_are_valid(conn):
    invalid = conn.execute(
        "SELECT COUNT(*) FROM Invoices "
        "WHERE status NOT IN ('Paid', 'Open', 'Overdue')"
    ).fetchone()[0]
    assert invalid == 0


def test_no_negative_amounts(conn):
    negative_lines = conn.execute(
        "SELECT COUNT(*) FROM InvoiceLines WHERE quantity <= 0 OR unit_price < 0"
    ).fetchone()[0]
    negative_payments = conn.execute(
        "SELECT COUNT(*) FROM Payments WHERE amount <= 0"
    ).fetchone()[0]
    assert negative_lines == 0
    assert negative_payments == 0


def test_due_date_after_issue_date(conn):
    bad_dates = conn.execute(
        "SELECT COUNT(*) FROM Invoices WHERE due_date < issue_date"
    ).fetchone()[0]
    assert bad_dates == 0


def test_payments_do_not_predate_invoice(conn):
    """A payment should never be recorded before the invoice was issued."""
    bad_payments = conn.execute(
        """
        SELECT COUNT(*) FROM Payments p
        JOIN Invoices i ON i.invoice_id = p.invoice_id
        WHERE p.payment_date < i.issue_date
        """
    ).fetchone()[0]
    assert bad_payments == 0


def test_products_have_positive_margin(conn):
    """Every product should be priced above its cost (sanity check on the
    synthetic data generation, not a business rule that always holds in
    the real world)."""
    bad_margin = conn.execute(
        "SELECT COUNT(*) FROM Products WHERE unit_price <= unit_cost"
    ).fetchone()[0]
    assert bad_margin == 0


def test_paid_status_implies_at_least_one_payment(conn):
    """Any invoice marked 'Paid' should have at least one row in Payments."""
    inconsistent = conn.execute(
        """
        SELECT COUNT(*) FROM Invoices i
        WHERE i.status = 'Paid'
        AND i.invoice_id NOT IN (SELECT invoice_id FROM Payments)
        """
    ).fetchone()[0]
    assert inconsistent == 0


def test_overdue_rate_varies_meaningfully_by_rep(conn):
    """Regression guard for the core storyline of this project: sales rep
    diligence should produce a real spread in overdue rates, not a flat
    distribution. If this ever fails, the data generation logic broke."""
    rows = conn.execute(
        """
        SELECT ROUND(SUM(CASE WHEN status = 'Overdue' THEN 1 ELSE 0 END) * 100.0
               / COUNT(*), 1) AS overdue_pct
        FROM Invoices
        GROUP BY rep_id
        """
    ).fetchall()
    rates = [r[0] for r in rows]
    assert max(rates) - min(rates) > 10, (
        "Expected at least a 10-point spread in overdue rate across reps"
    )
