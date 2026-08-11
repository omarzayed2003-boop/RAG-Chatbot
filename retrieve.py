import psycopg2
import os
from dotenv import load_dotenv
from embeddings import get_embedding

load_dotenv()


def search_documents(query, top_k=3):
    query_embedding = get_embedding(query)

    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    cur = conn.cursor()

    cur.execute("""
        SELECT content, category, embedding <=> %s::vector AS distance
        FROM documents
        ORDER BY distance ASC
        LIMIT %s;
    """, (query_embedding, top_k))

    results = cur.fetchall()
    cur.close()
    conn.close()

    # Returns a list of (content, category) tuples
    return [(row[0], row[1]) for row in results]
