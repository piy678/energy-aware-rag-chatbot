import os
import uuid

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from database import get_connection
from publisher import publish_document

app = FastAPI()

MAX_BYTES = 20 * 1024 * 1024
REGION = os.getenv("REGION", "EU")

# Must match shared/policy.py of the QA service.
CATEGORIES = {"sales_training", "company_policy", "campaign", "pricing",
              "hr_personal", "unreleased_product"}
SCOPES = {"regional", "global"}
ROLES = {"line_staff", "senior_manager"}


@app.get("/health")
def health():
    return {"status": "healthy"}


def read_pdf(file: UploadFile) -> bytes:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    content = file.file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 20 MB")
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="File is not a valid PDF")
    return content


def parse_roles(text: str) -> list[str]:
    roles = sorted({r.strip() for r in text.split(",") if r.strip()})
    if not roles or not set(roles) <= ROLES:
        raise HTTPException(
            status_code=400,
            detail="allowed_roles must be a comma-separated list of: " + ", ".join(sorted(ROLES)),
        )
    return roles


def start_processing(document_id, version):
    try:
        publish_document(document_id, version, REGION)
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


@app.post("/upload")
def upload_document(
    file: UploadFile = File(...),
    category: str = Form("company_policy"),
    scope: str = Form("regional"),
    allowed_roles: str = Form("line_staff,senior_manager"),
):
    if category not in CATEGORIES:
        raise HTTPException(status_code=400, detail="Unknown category")
    if scope not in SCOPES:
        raise HTTPException(status_code=400, detail="scope must be regional or global")
    roles = parse_roles(allowed_roles)
    content = read_pdf(file)

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO documents
                (filename, content, file_size, region, status, category, scope, allowed_roles)
                VALUES (%s, %s, %s, %s, 'pending', %s, %s, %s)
                RETURNING id, version
                """,
                (file.filename, content, len(content), REGION, category, scope, roles),
            )
            document_id, version = cur.fetchone()

    start_processing(document_id, version)

    return {
        "document_id": str(document_id),
        "filename": file.filename,
        "size": len(content),
        "status": "pending",
        "version": version,
        "category": category,
        "scope": scope,
        "allowed_roles": roles,
    }


@app.put("/documents/{document_id}")
def update_document(document_id: uuid.UUID, file: UploadFile = File(...)):
    """New content for an existing document: version + 1, status back to pending.
    The worker re-chunks it, and cached answers based on the old version stop being valid."""
    content = read_pdf(file)

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE documents
                SET filename = %s, content = %s, file_size = %s,
                    status = 'pending', version = version + 1
                WHERE id = %s
                RETURNING version
                """,
                (file.filename, content, len(content), document_id),
            )
            row = cur.fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Document not found")

    version = row[0]
    start_processing(document_id, version)

    return {
        "document_id": str(document_id),
        "filename": file.filename,
        "size": len(content),
        "status": "pending",
        "version": version,
    }