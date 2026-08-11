from sentence_transformers import SentenceTransformer

_model = SentenceTransformer("all-MiniLM-L6-v2")

def get_embedding(text):
    """Converts text into a 384-number vector representing its meaning."""
    embedding = _model.encode(text)
    return embedding.tolist()
