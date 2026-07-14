"""
Synthetic data generator for Financial Performance & Accounts Receivable Analytics.

Generates a SQLite database with realistic business logic, not random noise:
- Seasonality in sales (busier year-end close, quieter in August).
- Payment terms that vary by customer segment (SMB / Mid-Market / Enterprise).
- Payment behaviour that varies by customer segment AND by the diligence of
  the assigned sales rep in following up on collections -- this is what
  makes the "which reps collect worst" analysis meaningful rather than
  arbitrary.

Reference "today" for the dataset: 2024-12-31.
"""

import random
import sqlite3
from datetime import date, timedelta

from faker import Faker

random.seed(42)
fake = Faker("en_US")
Faker.seed(42)

TODAY = date(2024, 12, 31)
START_DATE = date(2022, 1, 1)
DB_PATH = "ar_analytics.db"

# -----------------------------------------------------------------------------
# Reference data
# -----------------------------------------------------------------------------
SECTORS = ["Retail", "Manufacturing", "Technology", "Food & Beverage",
           "Construction", "Healthcare", "Logistics", "Education"]
SEGMENTS = ["SMB", "Mid-Market", "Enterprise"]
CUSTOMER_COUNTRIES = ["Spain", "Portugal", "France", "Italy", "Germany"]

REGIONS = ["Madrid", "Catalonia", "Andalusia", "Valencia", "Basque Country"]

SUPPLIER_CATEGORIES = ["Raw materials", "Professional services",
                        "Logistics", "Technology", "Packaging"]

PRODUCT_NAMES = {
    "Raw materials": ["Steel", "Technical Plastic", "Paper Stock", "Electronic Components"],
    "Professional services": ["Consulting", "Technical Support", "Training"],
    "Logistics": ["Domestic Freight", "International Freight", "Warehousing"],
    "Technology": ["Software License", "Hosting", "IT Maintenance"],
    "Packaging": ["Boxes", "Labeling", "Shrink Film"],
}

PAYMENT_METHODS = ["Bank transfer", "Direct debit", "Card", "Cheque"]

# Payment terms (days) by customer segment
DUE_DAYS = {"SMB": 30, "Mid-Market": 45, "Enterprise": 60}

# Base collection behaviour by segment: (on_time, late, unpaid) -- before
# applying each rep's individual diligence multiplier.
BASE_PAYMENT_PROFILE = {
    "SMB": (0.55, 0.35, 0.10),
    "Mid-Market": (0.65, 0.30, 0.05),
    "Enterprise": (0.80, 0.18, 0.02),
}

N_CUSTOMERS = 60
N_SUPPLIERS = 18
N_PRODUCTS = 90
N_REPS = 10
N_INVOICES = 4200


def generate_reps():
    """Each rep has a diligence_score in [0.7, 1.3]: below 1.0 means the rep's
    customers are more likely to end up paying late or not at all, above 1.0
    means the opposite. This score is intentionally NOT exported to Power BI
    directly -- it's the underlying generative logic; the *effect* (higher
    overdue rate, worse DSO) is what analysts should discover in the data."""
    reps = []
    diligence_scores = {}
    for i in range(1, N_REPS + 1):
        region = REGIONS[(i - 1) % len(REGIONS)]
        diligence = round(random.uniform(0.7, 1.3), 2)
        reps.append((i, fake.name(), region))
        diligence_scores[i] = diligence
    return reps, diligence_scores


def generate_customers():
    customers = []
    for i in range(1, N_CUSTOMERS + 1):
        segment = random.choices(SEGMENTS, weights=[0.5, 0.35, 0.15])[0]
        signup_date = fake.date_between(start_date=date(2018, 1, 1),
                                         end_date=date(2023, 6, 30))
        customers.append((
            i,
            fake.company(),
            random.choice(SECTORS),
            segment,
            random.choices(CUSTOMER_COUNTRIES, weights=[0.7, 0.1, 0.08, 0.07, 0.05])[0],
            fake.city(),
            signup_date.isoformat(),
        ))
    return customers


def generate_suppliers():
    suppliers = []
    for i in range(1, N_SUPPLIERS + 1):
        suppliers.append((
            i,
            fake.company(),
            random.choice(SUPPLIER_CATEGORIES),
            random.choices(CUSTOMER_COUNTRIES, weights=[0.6, 0.1, 0.1, 0.1, 0.1])[0],
        ))
    return suppliers


def generate_products():
    products = []
    pid = 1
    for _ in range(N_PRODUCTS):
        category = random.choice(SUPPLIER_CATEGORIES)
        base_name = random.choice(PRODUCT_NAMES[category])
        supplier_id = random.randint(1, N_SUPPLIERS)
        cost = round(random.uniform(8, 500), 2)
        margin = random.uniform(1.15, 1.65)  # 15%-65% margin
        price = round(cost * margin, 2)
        products.append((
            pid, f"{base_name} {fake.word().capitalize()}",
            category, supplier_id, cost, price,
        ))
        pid += 1
    return products


def assign_customer_reps():
    """Each customer is assigned to exactly one rep for the whole relationship
    (a realistic account-management setup), so a rep's diligence consistently
    affects the same set of customers."""
    return {c: random.randint(1, N_REPS) for c in range(1, N_CUSTOMERS + 1)}


def seasonal_random_date(start: date, end: date) -> date:
    """Random date between two dates, weighted towards November/December
    (fiscal year-end) and away from August (holiday season)."""
    total_days = (end - start).days
    while True:
        offset = random.randint(0, total_days)
        candidate = start + timedelta(days=offset)
        weight = 1.0
        if candidate.month == 8:
            weight = 0.4
        elif candidate.month in (11, 12):
            weight = 1.6
        if random.random() < weight / 1.6:
            return candidate


def generate_invoices_lines_payments(customers, products, customer_rep_map,
                                      diligence_scores):
    invoices = []
    lines = []
    payments = []

    invoice_id = 1
    line_id = 1
    payment_id = 1

    customers_by_id = {c[0]: c for c in customers}

    for _ in range(N_INVOICES):
        customer_id = random.randint(1, N_CUSTOMERS)
        customer = customers_by_id[customer_id]
        segment = customer[3]
        rep_id = customer_rep_map[customer_id]
        diligence = diligence_scores[rep_id]

        signup_date = date.fromisoformat(customer[6])
        invoices_start = max(START_DATE, signup_date)
        if invoices_start >= TODAY:
            continue

        issue_date = seasonal_random_date(invoices_start, TODAY)
        due_days = DUE_DAYS[segment]
        due_date = issue_date + timedelta(days=due_days)

        payment_method_id = random.randint(1, len(PAYMENT_METHODS))

        # --- Invoice lines ---
        n_lines = random.randint(1, 6)
        line_products = random.sample(range(1, N_PRODUCTS + 1), n_lines)
        invoice_total = 0.0
        for prod_id in line_products:
            product = products[prod_id - 1]
            unit_price = product[5]
            quantity = random.randint(1, 40)
            discount_pct = random.choices([0, 5, 10, 15], weights=[0.6, 0.2, 0.15, 0.05])[0]
            line_amount = quantity * unit_price * (1 - discount_pct / 100)
            invoice_total += line_amount

            lines.append((
                line_id, invoice_id, prod_id, quantity, unit_price, discount_pct,
            ))
            line_id += 1

        # --- Payment behaviour: base profile adjusted by rep diligence ---
        on_time, late, unpaid = BASE_PAYMENT_PROFILE[segment]
        on_time_adj = min(on_time * diligence, 0.95)
        unpaid_adj = max(unpaid * (2 - diligence), 0.01)
        late_adj = max(1 - on_time_adj - unpaid_adj, 0.01)

        behaviour = random.choices(
            ["on_time", "late", "partial", "unpaid"],
            weights=[on_time_adj, late_adj * 0.7, late_adj * 0.3, unpaid_adj],
        )[0]

        if behaviour == "on_time" and due_date <= TODAY:
            payment_date = issue_date + timedelta(
                days=random.randint(1, max(due_days - 2, 1)))
            if payment_date <= TODAY:
                payments.append((payment_id, invoice_id, payment_date.isoformat(),
                                  round(invoice_total, 2)))
                payment_id += 1
            status = "Paid"

        elif behaviour == "on_time" and due_date > TODAY:
            status = "Open"

        elif behaviour == "late":
            delay = random.randint(5, 45)
            payment_date = due_date + timedelta(days=delay)
            if payment_date <= TODAY:
                payments.append((payment_id, invoice_id, payment_date.isoformat(),
                                  round(invoice_total, 2)))
                payment_id += 1
                status = "Paid"
            else:
                status = "Overdue" if due_date <= TODAY else "Open"

        elif behaviour == "partial":
            paid_amount = round(invoice_total * random.uniform(0.3, 0.7), 2)
            partial_payment_date = due_date + timedelta(days=random.randint(1, 30))
            if partial_payment_date <= TODAY:
                payments.append((payment_id, invoice_id,
                                  partial_payment_date.isoformat(), paid_amount))
                payment_id += 1
            status = "Overdue" if due_date <= TODAY else "Open"

        else:  # unpaid
            status = "Overdue" if due_date <= TODAY else "Open"

        invoices.append((
            invoice_id, customer_id, rep_id, issue_date.isoformat(),
            due_date.isoformat(), payment_method_id, status,
        ))
        invoice_id += 1

    return invoices, lines, payments


def main():
    reps, diligence_scores = generate_reps()
    customers = generate_customers()
    suppliers = generate_suppliers()
    products = generate_products()
    customer_rep_map = assign_customer_reps()
    invoices, lines, payments = generate_invoices_lines_payments(
        customers, products, customer_rep_map, diligence_scores)

    conn = sqlite3.connect(DB_PATH)
    with open("../sql/01_schema.sql", encoding="utf-8") as f:
        conn.executescript(f.read())

    conn.executemany("INSERT INTO Customers VALUES (?,?,?,?,?,?,?)", customers)
    conn.executemany("INSERT INTO SalesReps VALUES (?,?,?)", reps)
    conn.executemany("INSERT INTO Suppliers VALUES (?,?,?,?)", suppliers)
    conn.executemany("INSERT INTO Products VALUES (?,?,?,?,?,?)", products)
    conn.executemany("INSERT INTO PaymentMethods VALUES (?,?)",
                      list(enumerate(PAYMENT_METHODS, start=1)))
    conn.executemany("INSERT INTO Invoices VALUES (?,?,?,?,?,?,?)", invoices)
    conn.executemany("INSERT INTO InvoiceLines VALUES (?,?,?,?,?,?)", lines)
    conn.executemany("INSERT INTO Payments VALUES (?,?,?,?)", payments)

    conn.commit()

    print(f"Customers: {len(customers)}")
    print(f"Sales reps: {len(reps)}")
    print(f"Suppliers: {len(suppliers)}")
    print(f"Products: {len(products)}")
    print(f"Invoices: {len(invoices)}")
    print(f"Invoice lines: {len(lines)}")
    print(f"Payments: {len(payments)}")

    conn.close()


if __name__ == "__main__":
    main()
