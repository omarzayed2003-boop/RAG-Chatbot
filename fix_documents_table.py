# fix_documents_table.py
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

conn = psycopg2.connect(os.getenv("DATABASE_URL"))
cur = conn.cursor()
cur.execute("ALTER TABLE documents ADD COLUMN IF NOT EXISTS category TEXT;")
conn.commit()
cur.close()
conn.close()
print("documents.category column is ready.")
