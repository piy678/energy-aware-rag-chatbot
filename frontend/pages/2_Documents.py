import os

import psycopg
import streamlit as st

st.set_page_config(page_title="Documents", page_icon="🗂️")
st.title("Documents")
st.write("Uploaded documents and their processing status.")


def get_connection():
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
    )


def load_documents():
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, filename, file_size, region, status, created_at
                FROM documents
                ORDER BY created_at DESC
                """
            )
            columns = [c.name for c in cur.description]
            return [dict(zip(columns, row)) for row in cur.fetchall()]


def delete_document(document_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM documents WHERE id = %s", (document_id,))
            return cur.rowcount


if st.button("Refresh"):
    st.rerun()

try:
    rows = load_documents()
except Exception as exc:
    st.error(f"Database not reachable: {exc}")
    st.stop()

if not rows:
    st.info("No documents uploaded yet.")
    st.stop()

counts = {}
for row in rows:
    counts[row["status"]] = counts.get(row["status"], 0) + 1

cols = st.columns(len(counts))
for col, (status, count) in zip(cols, counts.items()):
    col.metric(status, count)

st.dataframe(rows)

st.divider()
st.subheader("Delete a document")

options = {
    f"{r['filename']} ({r['status']}, {r['created_at']:%Y-%m-%d %H:%M})": r["id"]
    for r in rows
}
label = st.selectbox("Document", list(options.keys()))
confirm = st.checkbox("I really want to delete this document (cannot be undone)")

if st.button("Delete", type="primary", disabled=not confirm):
    deleted = delete_document(options[label])
    st.success(f"Deleted {deleted} document(s). Click Refresh to update the list.")