# fix_embedding_dim.py
import psycopg2, os
from dotenv import load_dotenv
load_dotenv()

conn = psycopg2.connect(os.getenv("DATABASE_URL"))
cur = conn.cursor()

# Drop the old 1536-dim column entirely, then add it back at 384.
# This wipes any embeddings currently stored (rows themselves stay,
# just with no embedding) - you'll need to re-embed/re-ingest afterward.
cur.execute("ALTER TABLE documents DROP COLUMN embedding;")
cur.execute("ALTER TABLE documents ADD COLUMN embedding VECTOR(384);")
conn.commit()

cur.close()
conn.close()
print("documents.embedding recreated as VECTOR(384).")