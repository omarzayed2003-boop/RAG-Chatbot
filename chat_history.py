# chat_history.py
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()


def _get_conn():
    return psycopg2.connect(os.getenv("DATABASE_URL"))


def create_session(first_message):
    """Creates a new chat session. Uses a trimmed version of the first
    message as its title - this is what shows up in the sidebar list."""
    title = first_message.strip()
    if len(title) > 50:
        title = title[:50].rstrip() + "..."

    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO chat_sessions (title) VALUES (%s) RETURNING id;",
        (title,)
    )
    session_id = cur.fetchone()[0]
    conn.commit()
    cur.close()
    conn.close()
    return session_id


def add_message(session_id, role, content):
    """Saves one message. role is 'user' or 'bot'."""
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO chat_messages (session_id, role, content) VALUES (%s, %s, %s);",
        (session_id, role, content)
    )
    conn.commit()
    cur.close()
    conn.close()


def list_sessions():
    """Returns every chat session, newest first - this is what
    populates the sidebar."""
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT id, title, created_at FROM chat_sessions ORDER BY created_at DESC;"
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [
        {"id": r[0], "title": r[1], "created_at": r[2].isoformat()}
        for r in rows
    ]


def get_session_messages(session_id):
    """Returns every message in a session, oldest first - used to
    reload an old conversation when the user clicks it."""
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute(
        "SELECT role, content FROM chat_messages WHERE session_id = %s ORDER BY id ASC;",
        (session_id,)
    )
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return [{"role": r[0], "content": r[1]} for r in rows]


def delete_session(session_id):
    """Deletes a session (and its messages, via ON DELETE CASCADE).
    Returns True if a session actually existed and was deleted."""
    conn = _get_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM chat_sessions WHERE id = %s;", (session_id,))
    deleted = cur.rowcount > 0
    conn.commit()
    cur.close()
    conn.close()
    return deleted
