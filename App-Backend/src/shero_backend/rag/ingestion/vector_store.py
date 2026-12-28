import chromadb

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[4]

CHROMA_DIR = BACKEND_DIR / "data" / "chroma"

COLLECTION_NAME = "shero-faq-gemini"


def upsert_chunks(chunks, embeddings):
    """
    Insert or update FAQ chunks in ChromaDB.
    """

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Number of chunks and embeddings must match."
        )

    client = chromadb.PersistentClient(
        path=str(CHROMA_DIR)
    )

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=None,
        configuration={
            "hnsw": {
                "space": "cosine"
            }
        },
    )

    ids = []
    documents = []
    metadatas = []

    for index, chunk in enumerate(chunks):

        faq_id = str(chunk["faq_id"])

        chunk_id = f"{faq_id}_chunk_{index}"

        ids.append(chunk_id)

        documents.append(chunk["text"])

        metadatas.append({
            "faq_id": faq_id,
            "question": chunk["question"],
            "answer": chunk["answer"]
        })

    if ids:
        collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas
        )

    return {
        "collection": collection.name,
        "indexed": len(ids),
        "total": collection.count()
    }