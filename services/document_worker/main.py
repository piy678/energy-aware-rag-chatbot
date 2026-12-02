from database import load_document, save_chunks
from file_parser import extract_text
from chunking import split_text
from embeddings import generate_embeddings


def process_document(document_id):
    filename, content = load_document(document_id)

    text = extract_text(filename, content)

    chunks = split_text(text)

    if not chunks:
        raise ValueError("Document contains no text")

    embeddings = generate_embeddings(chunks)

    save_chunks(document_id, chunks, embeddings)

    print("Document successfully processed")
    print("Number of chunks:", len(chunks))


if __name__ == "__main__":
    document_id = input("Enter document ID: ")
    process_document(document_id)