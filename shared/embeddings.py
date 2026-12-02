from functools import lru_cache

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DIMENSIONS = 384


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME)


def embed_text(text):
    """Return the 384-dimension embedding of a question or a chunk."""
    return _model().encode(text, normalize_embeddings=True).tolist()