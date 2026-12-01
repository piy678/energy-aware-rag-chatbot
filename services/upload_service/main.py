import os

from fastapi import FastAPI, UploadFile, File, HTTPException
from database import get_connection
from publisher import publish_document

app = FastAPI()

MAX_BYTES = 20 * 1024 * 1024
REGION = os.getenv("REGION", "EU")


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/upload")
def upload_document(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")

    content = file.file.read(MAX_BYTES + 1)

    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 20 MB")

    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="File is not a valid PDF")

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO documents
                (filename, content, file_size, region, status)
                VALUES (%s, %s, %s, %s, 'pending')
                RETURNING id
                """,
                (file.filename, content, len(content), REGION),
            )
            document_id = cur.fetchone()[0]

    try:
        publish_document(document_id)
    except Exception as exc:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE documents SET status = 'failed' WHERE id = %s",
                    (document_id,),
                )
        raise HTTPException(
            status_code=503,
            detail="Processing could not be started. Please upload again.",
        ) from exc

    return {
        "document_id": str(document_id),
        "filename": file.filename,
        "size": len(content),
        "status": "pending",
    }