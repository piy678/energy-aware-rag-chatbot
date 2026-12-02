import os
import psycopg
from pgvector.psycopg import register_vector


def get_connection():
    conn = psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    )
    register_vector(conn)
    return conn


def load_document(document_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT filename, content FROM documents WHERE id = %s",
                (document_id,)
            )
            result = cur.fetchone()

            if result is None:
                raise ValueError("Document not found")

            filename, content = result
            return filename, bytes(content)


def save_chunks(document_id, chunks, embeddings):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM document_chunks WHERE document_id = %s",
                (document_id,)
            )

            for i, (chunk, embedding) in enumerate(
                zip(chunks, embeddings, strict=True)
            ):
                cur.execute(
                    """
                    INSERT INTO document_chunks
                    (document_id, chunk_index, content, embedding)
                    VALUES (%s, %s, %s, %s::vector)
                    """,
                    (document_id, i, chunk, embedding)
                )

            cur.execute(
                "UPDATE documents SET status = 'ready' WHERE id = %s",
                (document_id,)
            )

def update_document_status(document_id, status):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE documents
                SET status = %s
                WHERE id = %s
                """,
                (status, document_id)
            )