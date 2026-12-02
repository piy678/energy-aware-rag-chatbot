from io import BytesIO

from docx import Document

from pdf_parser import extract_text as extract_pdf_text


def extract_docx_text(content):
    document = Document(BytesIO(content))

    parts = [paragraph.text for paragraph in document.paragraphs]

    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text for cell in row.cells))

    return "\n".join(parts)


def extract_text(filename, content):
    name = filename.lower()

    if name.endswith(".pdf"):
        return extract_pdf_text(content)

    if name.endswith(".csv"):
        # utf-8-sig entfernt das BOM, das Excel beim Speichern oft mitschreibt
        return content.decode("utf-8-sig", errors="replace")

    if name.endswith(".docx"):
        return extract_docx_text(content)

    raise ValueError(f"Unsupported file type: {filename}")