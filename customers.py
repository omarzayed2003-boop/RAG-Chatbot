import psycopg2
import os
import json
from dotenv import load_dotenv
from embeddings import get_embedding

load_dotenv()


def _get_conn():
    return psycopg2.connect(os.getenv("DATABASE_URL"))


def _build_profile_text(name, customer_id, vendor_code, loan_history, debt, gender, extra_info=None):
    text = (
        f"Customer name: {name}. Customer ID: {customer_id}. "
        f"Gender: {gender}. Vendor code: {vendor_code}. "
        f"Loan history: {loan_history}. Current debt: {debt}."
    )
    if extra_info:
        extras = ". ".join(f"{k}: {v}" for k, v in extra_info.items())
        text += f" {extras}."
    return text

def query_customers_advanced(gender=None, order_by=None, order_dir="DESC", limit=5):
    """Flexible query for aggregate-style questions like 'highest debt
    female customer' or 'customers with no loan history'.
    order_by must be one of the known numeric/text columns.
    """
    allowed_order_cols = {"debt", "name", "customer_id", "vendor_code"}
    if order_by not in allowed_order_cols:
        order_by = "debt"
    order_dir = "DESC" if str(order_dir).upper() != "ASC" else "ASC"

    where_clauses, values = [], []
    if gender:
        where_clauses.append("LOWER(gender) = LOWER(%s)")
        values.append(gender)

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(f"""
        SELECT customer_id, name, vendor_code, loan_history, debt, gender, extra_info
        FROM customers
        {where_sql}
        ORDER BY {order_by} {order_dir}
        LIMIT %s;
    """, (*values, limit))
    rows = cur.fetchall()
    cur.close()
    conn.close()

    return [
        {
            "customer_id": r[0], "name": r[1], "vendor_code": r[2],
            "loan_history": r[3], "debt": r[4], "gender": r[5],
            "extra_info": r[6],
        }
        for r in rows
    ]

def get_customer_by_identifier(identifier):
    """Exact lookup by customer_id or name (case-insensitive).
    Returns a dict matching the shape used elsewhere, or None if not found.
    Unlike search_customers, this does NOT use embedding similarity -
    it's an exact match, so 'Youssef Ali' can't accidentally resolve to
    'Ahmed Hassan'.
    """
    if not identifier:
        return None

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT customer_id, name, vendor_code, loan_history, debt, gender, extra_info
        FROM customers
        WHERE customer_id = %s OR LOWER(name) = LOWER(%s)
        LIMIT 1;
    """, (identifier, identifier))
    row = cur.fetchone()
    cur.close()
    conn.close()

    if not row:
        return None

    return {
        "customer_id": row[0], "name": row[1], "vendor_code": row[2],
        "loan_history": row[3], "debt": row[4], "gender": row[5],
        "extra_info": row[6],
    }




def add_customer(name, customer_id, vendor_code, loan_history, debt, gender=None, **extra_info):
    """Adds a new customer, or updates them if customer_id already exists.
    Any extra keyword args (fields not in the standard schema) are stored
    in extra_info (JSONB) — no migration needed to add a new attribute."""
    text = _build_profile_text(name, customer_id, vendor_code, loan_history, debt, gender, extra_info)
    embedding = get_embedding(text)

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO customers (customer_id, name, vendor_code, loan_history, debt, gender, embedding, extra_info)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (customer_id) DO UPDATE SET
            name = EXCLUDED.name,
            vendor_code = EXCLUDED.vendor_code,
            loan_history = EXCLUDED.loan_history,
            debt = EXCLUDED.debt,
            gender = EXCLUDED.gender,
            embedding = EXCLUDED.embedding,
            extra_info = customers.extra_info || EXCLUDED.extra_info;
    """, (customer_id, name, vendor_code, loan_history, debt, gender, embedding, json.dumps(extra_info)))
    conn.commit()
    cur.close()
    conn.close()


def update_customer_field(customer_id, **fields):
    """Update one or more fields on an existing customer without
    re-supplying every field. Known columns update directly;
    anything else merges into extra_info."""
    known_columns = {"name", "vendor_code", "loan_history", "debt", "gender"}
    set_clauses, values, extra_updates = [], [], {}

    for key, value in fields.items():
        if key in known_columns:
            set_clauses.append(f"{key} = %s")
            values.append(value)
        else:
            extra_updates[key] = value

    if extra_updates:
        set_clauses.append("extra_info = extra_info || %s::jsonb")
        values.append(json.dumps(extra_updates))

    if not set_clauses:
        return

    conn = _get_conn()
    cur = conn.cursor()
    values.append(customer_id)
    cur.execute(f"UPDATE customers SET {', '.join(set_clauses)} WHERE customer_id = %s;", values)
    conn.commit()
    cur.close()
    conn.close()


def add_customer_column(column_name, column_type="TEXT"):
    """Adds a real, permanent column to the customers table — use this
    when a new field should be a proper queryable column rather than
    living inside extra_info."""
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(f"ALTER TABLE customers ADD COLUMN IF NOT EXISTS {column_name} {column_type};")
    conn.commit()
    cur.close()
    conn.close()


def search_customers(query, top_k=1):
    query_embedding = get_embedding(query)
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT customer_id, name, vendor_code, loan_history, debt, gender, extra_info,
               embedding <=> %s::vector AS distance
        FROM customers
        ORDER BY distance ASC
        LIMIT %s;
    """, (query_embedding, top_k))
    rows = cur.fetchall()
    cur.close()
    conn.close()

    return [
        {
            "customer_id": r[0], "name": r[1], "vendor_code": r[2],
            "loan_history": r[3], "debt": r[4], "gender": r[5],
            "extra_info": r[6], "distance": r[7],
        }
        for r in rows
    ]
