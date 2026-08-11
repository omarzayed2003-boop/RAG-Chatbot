# document_ingest.py
import os
from pypdf import PdfReader
import docx
from embeddings import get_embedding
import psycopg2
from dotenv import load_dotenv

load_dotenv()


def extract_text(file_path):
    """Extract raw text from a PDF, DOCX, or TXT file."""
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        reader = PdfReader(file_path)
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    elif ext == ".docx":
        doc = docx.Document(file_path)
        return "\n".join(p.text for p in doc.paragraphs)

    elif ext == ".txt":
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()

    else:
        raise ValueError(f"Unsupported file type: {ext}")


def chunk_text(text, chunk_size=200, overlap=40):
    """Splits text into overlapping word-based chunks."""
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


def ingest_document(file_path, category="uploaded_docs"):
    """Extracts, chunks, embeds, and stores an uploaded document
    into the documents table for retrieval."""
    text = extract_text(file_path)
    chunks = chunk_text(text)

    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    cur = conn.cursor()

    for chunk in chunks:
        embedding = get_embedding(chunk)
        cur.execute(
            "INSERT INTO documents (content, category, embedding) VALUES (%s, %s, %s)",
            (chunk, category, embedding)
        )

    conn.commit()
    cur.close()
    conn.close()
    print(f"Ingested {len(chunks)} chunks from {file_path} into category '{category}'")
    return len(chunks)