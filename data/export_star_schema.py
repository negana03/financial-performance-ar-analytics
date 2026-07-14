"""
Exports the normalized schema (SQLite) to a star schema in CSV, ready to
import into Power BI: conformed dimensions (Customer, Product, Date,
Payment Method, Sales Rep) and two fact tables (Invoice Lines and Payments)
that share those dimensions.
"""

import sqlite3
import pandas as pd
from datetime import date

DB_PATH = "ar_analytics.db"
OUT_DIR = "../export"


def build_dim_date(min_date: date, max_date: date) -> pd.DataFrame:
    dates = pd.date_range(min_date, max_date, freq="D")
    df = pd.DataFrame({"date": dates})
    df["year"] = df["date"].dt.year
    df["month_num"] = df["date"].dt.month
    df["month_name"] = df["date"].dt.strftime("%B")
    df["quarter"] = df["date"].dt.quarter
    df["year_month"] = df["date"].dt.strftime("%Y-%m")
    df["day_of_week"] = df["date"].dt.day_name()
    df["is_weekend"] = df["date"].dt.weekday >= 5
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    return df


def main():
    conn = sqlite3.connect(DB_PATH)

    customers = pd.read_sql_query("SELECT * FROM Customers", conn)
    reps = pd.read_sql_query("SELECT * FROM SalesReps", conn)
    suppliers = pd.read_sql_query("SELECT * FROM Suppliers", conn)
    products = pd.read_sql_query("SELECT * FROM Products", conn)
    payment_methods = pd.read_sql_query("SELECT * FROM PaymentMethods", conn)
    invoices = pd.read_sql_query("SELECT * FROM Invoices", conn)
    lines = pd.read_sql_query("SELECT * FROM InvoiceLines", conn)
    payments = pd.read_sql_query("SELECT * FROM Payments", conn)

    # ---------------------------------------------------------------
    # Dim_Customer
    # ---------------------------------------------------------------
    dim_customer = customers.rename(columns={"name": "customer_name"})
    dim_customer.to_csv(f"{OUT_DIR}/Dim_Customer.csv", index=False)

    # ---------------------------------------------------------------
    # Dim_SalesRep
    # ---------------------------------------------------------------
    dim_rep = reps.rename(columns={"name": "rep_name"})
    dim_rep.to_csv(f"{OUT_DIR}/Dim_SalesRep.csv", index=False)

    # ---------------------------------------------------------------
    # Dim_Product (with supplier data denormalized)
    # ---------------------------------------------------------------
    dim_product = products.merge(
        suppliers.rename(columns={"name": "supplier_name",
                                   "category": "supplier_category",
                                   "country": "supplier_country"}),
        on="supplier_id", how="left",
    )
    dim_product = dim_product.rename(columns={"name": "product_name",
                                               "category": "product_category"})
    dim_product.to_csv(f"{OUT_DIR}/Dim_Product.csv", index=False)

    # ---------------------------------------------------------------
    # Dim_PaymentMethod
    # ---------------------------------------------------------------
    payment_methods.rename(columns={"name": "payment_method_name"}).to_csv(
        f"{OUT_DIR}/Dim_PaymentMethod.csv", index=False)

    # ---------------------------------------------------------------
    # Dim_Date
    # ---------------------------------------------------------------
    min_date = pd.to_datetime(invoices["issue_date"]).min()
    max_date = max(
        pd.to_datetime(invoices["due_date"]).max(),
        pd.to_datetime(payments["payment_date"]).max(),
    )
    dim_date = build_dim_date(min_date.date(), max_date.date())
    dim_date.to_csv(f"{OUT_DIR}/Dim_Date.csv", index=False)

    # ---------------------------------------------------------------
    # Fact_InvoiceLines (grain: one row per invoice line)
    # ---------------------------------------------------------------
    fact_lines = lines.merge(
        invoices[["invoice_id", "customer_id", "rep_id", "issue_date",
                  "due_date", "payment_method_id", "status"]],
        on="invoice_id", how="left",
    )
    fact_lines = fact_lines.merge(
        products[["product_id", "unit_cost"]], on="product_id", how="left"
    )

    fact_lines["line_amount"] = (
        fact_lines["quantity"] * fact_lines["unit_price"]
        * (1 - fact_lines["discount_pct"] / 100)
    ).round(2)
    fact_lines["line_cost"] = (
        fact_lines["quantity"] * fact_lines["unit_cost"]
    ).round(2)
    fact_lines["line_margin"] = (
        fact_lines["line_amount"] - fact_lines["line_cost"]
    ).round(2)

    fact_lines = fact_lines.rename(columns={"status": "invoice_status"})
    fact_lines = fact_lines[[
        "line_id", "invoice_id", "customer_id", "rep_id", "product_id",
        "issue_date", "due_date", "payment_method_id", "invoice_status",
        "quantity", "unit_price", "discount_pct",
        "line_amount", "line_cost", "line_margin",
    ]]
    fact_lines.to_csv(f"{OUT_DIR}/Fact_InvoiceLines.csv", index=False)

    # ---------------------------------------------------------------
    # Fact_Payments (grain: one payment; includes customer_id and
    # rep_id for straightforward collection analysis)
    # ---------------------------------------------------------------
    fact_payments = payments.merge(
        invoices[["invoice_id", "customer_id", "rep_id", "issue_date"]],
        on="invoice_id", how="left",
    )
    fact_payments["days_to_payment"] = (
        pd.to_datetime(fact_payments["payment_date"])
        - pd.to_datetime(fact_payments["issue_date"])
    ).dt.days
    fact_payments = fact_payments[[
        "payment_id", "invoice_id", "customer_id", "rep_id",
        "payment_date", "amount", "days_to_payment",
    ]]
    fact_payments.to_csv(f"{OUT_DIR}/Fact_Payments.csv", index=False)

    conn.close()

    print("Exported to", OUT_DIR)
    print(" - Dim_Customer:", dim_customer.shape)
    print(" - Dim_SalesRep:", dim_rep.shape)
    print(" - Dim_Product:", dim_product.shape)
    print(" - Dim_PaymentMethod:", payment_methods.shape)
    print(" - Dim_Date:", dim_date.shape)
    print(" - Fact_InvoiceLines:", fact_lines.shape)
    print(" - Fact_Payments:", fact_payments.shape)


if __name__ == "__main__":
    main()
