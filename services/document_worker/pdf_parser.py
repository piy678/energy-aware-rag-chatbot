from pypdf import PdfReader
from io import BytesIO


def extract_text(content: bytes) -> str:
    reader = PdfReader(BytesIO(content))

    text = ""

    for page in reader.pages:
        text += (page.extract_text() or "") + "\n"

    return text