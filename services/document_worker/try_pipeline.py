from pdf_parser import extract_text
from chunking import split_text
from embeddings import generate_embeddings


def main():
    with open("test.pdf", "rb") as file:
        content = file.read()

    text = extract_text(content)
    chunks = split_text(text)

    print("Number of chunks:", len(chunks))

    for i, chunk in enumerate(chunks):
        print(f"\nChunk {i + 1}:")
        print(chunk)

    embeddings = generate_embeddings(chunks)

    print("Number of embeddings:", len(embeddings))
    print("Embedding dimensions:", len(embeddings[0]))
    print("First embedding:", embeddings[0][:5])


if __name__ == "__main__":
    main()