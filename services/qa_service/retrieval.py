import os

import psycopg

from shared import embeddings, policy

TOP_K = int(os.getenv("RETRIEVAL_TOP_K", "4"))
# ASSUMPTION, to be tuned: cosine distance above this means "not relevant".
MAX_DISTANCE = float(os.getenv("RETRIEVAL_MAX_DISTANCE", "0.6"))

# Permission, region and readiness are enforced in the query itself (ADR-004):
# a document the user may not read never leaves the database.
SEARCH_SQL = """
SELECT d.id, d.version, d.category, c.content, c.embedding <=> %(vec)s::vector AS distance
FROM document_chunks c
JOIN documents d ON d.id = c.document_id
WHERE d.status = 'ready'
  AND %(role)s = ANY(d.allowed_roles)
  AND (d.scope = 'global' OR d.region = ANY(%(regions)s))
ORDER BY distance
LIMIT %(k)s
"""

# Used on every cache hit: which of these documents are still readable, and at which version?
STATE_SQL = """
SELECT id, version FROM documents
WHERE id = ANY(%(ids)s::uuid[])
  AND status = 'ready'
  AND %(role)s = ANY(allowed_roles)
  AND (scope = 'global' OR region = ANY(%(regions)s))
"""


def get_connection():
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    )


def _run(sql, params, conn):
    own = conn is None
    conn = conn or get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        if own:
            conn.close()


def search(question, role, regions, k=TOP_K, max_distance=MAX_DISTANCE, conn=None):
    """Closest chunks the role may read, in permitted regions. Same embedding model as the worker."""
    params = {"vec": embeddings.embed_text(question), "role": role,
              "regions": list(regions), "k": k}
    rows = _run(SEARCH_SQL, params, conn)
    return [
        {"document_id": str(r[0]), "version": r[1], "category": r[2],
         "content": r[3], "distance": float(r[4])}
        for r in rows if r[4] <= max_distance
    ]


def current_state(doc_ids, role, regions, conn=None):
    """{document_id: current version} for the documents that are still ready and readable."""
    params = {"ids": list(doc_ids), "role": role, "regions": list(regions)}
    return {str(r[0]): r[1] for r in _run(STATE_SQL, params, conn)}


def ttl_for_categories(categories):
    """Shortest lifetime wins; any category with 0 (or an unknown one) means never cache."""
    ttls = [policy.CATEGORY_TTL_SECONDS.get(c, 0) for c in categories]
    return 0 if not ttls or 0 in ttls else min(ttls)