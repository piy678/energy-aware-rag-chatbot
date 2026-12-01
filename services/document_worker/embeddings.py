from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")


def generate_embeddings(chunks: list[str]) -> list:
    embeddings = model.encode(chunks)
    return embeddings.tolist()