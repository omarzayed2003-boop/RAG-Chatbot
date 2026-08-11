 # check_documents.py
import psycopg2, os
from dotenv import load_dotenv
load_dotenv()

conn = psycopg2.connect(os.getenv("DATABASE_URL"))
cur = conn.cursor()
cur.execute("SELECT id, category, LEFT(content, 60) FROM documents WHERE category = 'policy_handbook';")
for row in cur.fetchall():
    print(row)
cur.close()
conn.close()   
