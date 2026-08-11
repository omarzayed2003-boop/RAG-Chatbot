import psycopg2
from dotenv import load_dotenv
import os

load_dotenv()

conn = psycopg2.connect(os.getenv("DATABASE_URL"))
cur = conn.cursor()

cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")

# General banking knowledge / solutions (loans, fraud, disputes, etc.)
cur.execute("""
    CREATE TABLE IF NOT EXISTS documents (
        id SERIAL PRIMARY KEY,
        content TEXT NOT NULL,
        category TEXT,
        embedding VECTOR(384)
    );
""")

# Structured customer records
#cur.execute("""
#    CREATE TABLE IF NOT EXISTS customers (
#        id SERIAL PRIMARY KEY,
#        customer_id TEXT UNIQUE,
#        name TEXT,
#        vendor_code TEXT,
#        loan_history TEXT,
#        debt NUMERIC,
#        gender TEXT,
 #       embedding VECTOR(384)
 #   );
#""")

cur.execute("""
    CREATE TABLE IF NOT EXISTS customers (
        id SERIAL PRIMARY KEY,
        customer_id TEXT UNIQUE NOT NULL,
        name TEXT,
        gender TEXT,
        vendor_code TEXT,
        loan_history TEXT,
        debt NUMERIC,
        embedding VECTOR(384),
        extra_info JSONB DEFAULT '{}'::jsonb
    );
""")
conn.commit()

# Safe to rerun: adds the gender column if this table already existed
# from before without it.
cur.execute("ALTER TABLE customers ADD COLUMN IF NOT EXISTS gender TEXT;")

conn.commit()
cur.close()
conn.close()
print("Tables ready: documents (general knowledge), customers (structured records incl. gender).")
