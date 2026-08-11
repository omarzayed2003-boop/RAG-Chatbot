import psycopg2
import os
from dotenv import load_dotenv
from embeddings import get_embedding

load_dotenv()


def _get_conn():
    return psycopg2.connect(os.getenv("DATABASE_URL"))


def list_documents(category=None):
    """Returns all documents, optionally filtered by category.
    Does NOT return the embedding itself (no reason to send 384 floats
    to the frontend) - just id, category, and content."""
    conn = _get_conn()
    cur = conn.cursor()

    if category:
        cur.execute(
            "SELECT id, category, content FROM documents WHERE category = %s ORDER BY id DESC;",
            (category,)
        )
    else:
        cur.execute("SELECT id, category, content FROM documents ORDER BY id DESC;")

    rows = cur.fetchall()
    cur.close()
    conn.close()

    return [{"id": r[0], "category": r[1], "content": r[2]} for r in rows]


def get_document(doc_id):
    """Fetch a single document by id, or None if it doesn't exist."""
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id, category, content FROM documents WHERE id = %s;", (doc_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()

    if not row:
        return None
    return {"id": row[0], "category": row[1], "content": row[2]}


def update_document(doc_id, content=None, category=None):
    """Updates a document's content and/or category. If content changes,
    the embedding is regenerated so search stays accurate - this is the
    step that was missing for customer updates, don't skip it here."""
    existing = get_document(doc_id)
    if not existing:
        return None

    new_content = content if content is not None else existing["content"]
    new_category = category if category is not None else existing["category"]

    conn = _get_conn()
    cur = conn.cursor()

    if content is not None:
        new_embedding = get_embedding(new_content)
        cur.execute(
            "UPDATE documents SET content = %s, category = %s, embedding = %s WHERE id = %s;",
            (new_content, new_category, new_embedding, doc_id)
        )
    else:
        cur.execute(
            "UPDATE documents SET category = %s WHERE id = %s;",
            (new_category, doc_id)
        )

    conn.commit()
    cur.close()
    conn.close()

    return {"id": doc_id, "category": new_category, "content": new_content}


def delete_document(doc_id):
    """Deletes a document. Returns True if a row was actually deleted."""
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM documents WHERE id = %s;", (doc_id,))
    deleted = cur.rowcount > 0
    conn.commit()
    cur.close()
    conn.close()
    return deleted
