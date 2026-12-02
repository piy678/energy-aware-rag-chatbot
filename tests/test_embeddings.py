from shared import embeddings


def test_embedding_has_384_dimensions():
    vector = embeddings.embed_text("What tone does the brand guide require?")
    assert len(vector) == embeddings.DIMENSIONS