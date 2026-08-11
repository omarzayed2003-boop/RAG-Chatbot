from flask import Flask, request, jsonify, render_template, send_file
from chatbot import ask_bot
from customers import add_customer
from export_customers import export_customers_to_excel
from werkzeug.utils import secure_filename
from document_ingest import ingest_document
from documents_manager import list_documents, get_document, update_document, delete_document
from chat_history import (
    create_session,
    add_message,
    list_sessions,
    get_session_messages,
    delete_session,
)
import os

app = Flask(__name__)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    user_message = (data.get("message") or "").strip()
    session_id = data.get("session_id")

    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    try:
        if not session_id:
            session_id = create_session(user_message)
 
        add_message(session_id, "user", user_message)

        result = ask_bot(user_message)
        add_message(session_id, "bot", result.get("answer") or "")

        result["session_id"] = session_id
        return jsonify(result)
    except Exception as e:
        print(f"Error in ask_bot: {e}")
        return jsonify({"error": "Something went wrong on the server."}), 500

@app.route("/chat-sessions", methods=["GET"])
def chat_sessions_list():
    try:
        return jsonify({"sessions": list_sessions()})
    except Exception as e:
        print(f"Error listing sessions: {e}")
        return jsonify({"error": "Could not load chat history."}), 500
 
 
@app.route("/chat-sessions/<int:session_id>", methods=["GET"])
def chat_sessions_get(session_id):
    try:
        return jsonify({"messages": get_session_messages(session_id)})
    except Exception as e:
        print(f"Error loading session: {e}")
        return jsonify({"error": "Could not load that chat."}), 500
 
 
@app.route("/chat-sessions/<int:session_id>", methods=["DELETE"])
def chat_sessions_delete(session_id):
    try:
        deleted = delete_session(session_id)
        if not deleted:
            return jsonify({"error": "Chat not found."}), 404
        return jsonify({"answer": "Chat deleted."})
    except Exception as e:
        print(f"Error deleting session: {e}")
        return jsonify({"error": "Could not delete chat."}), 500

@app.route("/add-customer", methods=["POST"])
def add_customer_route():
    data = request.get_json(silent=True) or {}

    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Name is required."}), 400

    customer_id = (data.get("customer_id") or "").strip() or name
    gender = (data.get("gender") or "").strip() or None
    vendor_code = (data.get("vendor_code") or "").strip() or None
    loan_history = (data.get("loan_history") or "").strip() or None

    debt_raw = data.get("debt")
    try:
        debt = float(debt_raw) if debt_raw not in (None, "") else 0
    except (TypeError, ValueError):
        debt = 0

    try:
        add_customer(
            name=name,
            customer_id=customer_id,
            vendor_code=vendor_code,
            loan_history=loan_history,
            debt=debt,
            gender=gender,
        )
        return jsonify({"answer": f"Added {name} ({customer_id}) to the system."})
    except Exception as e:
        print(f"Error in add_customer: {e}")
        return jsonify({"error": "Could not add the customer."}), 500


@app.route("/export-excel", methods=["GET"])
def export_excel():
    try:
        path = export_customers_to_excel("customers_export.xlsx")
        return send_file(
            os.path.abspath(path),
            as_attachment=True,
            download_name="customers_export.xlsx",
        )
    except Exception as e:
        print(f"Error exporting to Excel: {e}")
        return jsonify({"error": "Could not generate the Excel file."}), 500

@app.route("/upload-document", methods=["POST"])
def upload_document():
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded."}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected."}), 400

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({"error": f"Unsupported file type: {ext}"}), 400

    filename = secure_filename(file.filename)
    file_path = os.path.join(UPLOAD_DIR, filename)
    file.save(file_path)

    category = request.form.get("category", "uploaded_docs")

    try:
        chunk_count = ingest_document(file_path, category=category)
        return jsonify({
            "answer": f"Processed '{filename}' into {chunk_count} searchable chunks."
        })
    except Exception as e:
        print(f"Error ingesting document: {e}")
        return jsonify({"error": "Could not process the document."}), 500

    # ... your existing routes stay as-is, add these:

@app.route("/documents", methods=["GET"])
def documents_list():
    category = request.args.get("category")
    try:
        docs = list_documents(category=category)
        return jsonify({"documents": docs})
    except Exception as e:
        print(f"Error listing documents: {e}")
        return jsonify({"error": "Could not load documents."}), 500


@app.route("/documents/<int:doc_id>", methods=["GET"])
def documents_get(doc_id):
    try:
        doc = get_document(doc_id)
        if not doc:
            return jsonify({"error": "Document not found."}), 404
        return jsonify(doc)
    except Exception as e:
        print(f"Error fetching document: {e}")
        return jsonify({"error": "Could not fetch document."}), 500


@app.route("/documents/<int:doc_id>", methods=["PUT"])
def documents_update(doc_id):
    data = request.get_json(silent=True) or {}
    content = data.get("content")
    category = data.get("category")

    if content is not None and not content.strip():
        return jsonify({"error": "Content cannot be empty."}), 400

    try:
        updated = update_document(doc_id, content=content, category=category)
        if not updated:
            return jsonify({"error": "Document not found."}), 404
        return jsonify({"answer": "Document updated.", "document": updated})
    except Exception as e:
        print(f"Error updating document: {e}")
        return jsonify({"error": "Could not update document."}), 500


@app.route("/documents/<int:doc_id>", methods=["DELETE"])
def documents_delete(doc_id):
    try:
        deleted = delete_document(doc_id)
        if not deleted:
            return jsonify({"error": "Document not found."}), 404
        return jsonify({"answer": "Document deleted."})
    except Exception as e:
        print(f"Error deleting document: {e}")
        return jsonify({"error": "Could not delete document."}), 500

if __name__ == "__main__":
    app.run(debug=True, port=5000)