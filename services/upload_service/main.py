import os
from uuid import UUID

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from database import get_connection
from publisher import publish_document

app = FastAPI()

MAX_BYTES = 20 * 1024 * 1024
ALLOWED_EXTENSIONS = (".pdf", ".csv", ".docx")
ALLOWED_SCOPES = ("regional", "global")
REGION = os.getenv("REGION", "EU")
DEMO_UPLOAD_TOKEN = os.getenv("DEMO_UPLOAD_TOKEN", "")


def require_demo_identity(x_demo_token: str | None = Header(default=None)):
    # Shared demo identity: a simple gate for the demo, not real authentication.
    if not DEMO_UPLOAD_TOKEN or x_demo_token != DEMO_UPLOAD_TOKEN:
        raise HTTPException(status_code=401, detail="Missing or invalid demo identity")


def read_upload(file: UploadFile):
    filename = file.filename or ""
    lower = filename.lower()

    if not lower.endswith(ALLOWED_EXTENSIONS):
        raise HTTPException(status_code=400, detail="Only PDF, CSV and Word (.docx) files are allowed")

    content = file.file.read(MAX_BYTES + 1)

    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 20 MB")

    if lower.endswith(".pdf") and not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="File is not a valid PDF")

    return filename, content


def mark_failed(document_id):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE documents SET status = 'failed' WHERE id = %s",
                (document_id,),
            )


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/upload", dependencies=[Depends(require_demo_identity)])
def upload_document(
    file: UploadFile = File(...),
    category: str = Form("general"),
    scope: str = Form("regional"),
    allowed_roles: str = Form(""),
):
    if scope not in ALLOWED_SCOPES:
        raise HTTPException(status_code=400, detail="scope must be 'regional' or 'global'")

    category = category.strip() or "general"
    roles = [role.strip() for role in allowed_roles.split(",") if role.strip()]

    filename, content = read_upload(file)

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO documents
                (filename, content, file_size, region, status, category, scope, allowed_roles)
                VALUES (%s, %s, %s, %s, 'pending', %s, %s, %s)
                RETURNING id
                """,
                (filename, content, len(content), REGION, category, scope, roles),
            )
            document_id = cur.fetchone()[0]

    try:
        publish_document(document_id)
    except Exception as exc:
        mark_failed(document_id)
        raise HTTPException(
            status_code=503,
            detail="Processing could not be started. Please upload again.",
        ) from exc

    return {
        "document_id": str(document_id),
        "filename": filename,
        "size": len(content),
        "status": "pending",
        "category": category,
        "scope": scope,
        "allowed_roles": roles,
    }


@app.put("/documents/{document_id}", dependencies=[Depends(require_demo_identity)])
def update_document(document_id: UUID, file: UploadFile = File(...)):
    filename, content = read_upload(file)

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE documents
                SET filename = %s, content = %s, file_size = %s,
                    version = version + 1, status = 'pending'
                WHERE id = %s
                RETURNING version
                """,
                (filename, content, len(content), document_id),
            )
            row = cur.fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        publish_document(document_id)
    except Exception as exc:
        mark_failed(document_id)
        raise HTTPException(
            status_code=503,
            detail="Processing could not be started. Please try again.",
        ) from exc

    return {
        "document_id": str(document_id),
        "filename": filename,
        "size": len(content),
        "version": row[0],
        "status": "pending",
    }