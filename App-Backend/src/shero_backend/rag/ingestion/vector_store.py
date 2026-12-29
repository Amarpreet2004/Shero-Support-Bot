import chromadb
from collections import defaultdict

from shero_backend.config.settings import INDEX_DIR, COLLECTION_NAME


def upsert_chunks(chunks, embeddings, index_dir=INDEX_DIR):
    """Store a candidate's FAQ chunks in its own Chroma directory."""
    if len(chunks) != len(embeddings):
        raise ValueError("Chunks and embeddings count must match")

    client = chromadb.PersistentClient(path=str(index_dir))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=None,
        configuration={"hnsw": {"space": "cosine"}}
    )

    counts = defaultdict(int)
    ids, documents, metadatas = [], [], []

    for chunk in chunks:
        faq_id = str(chunk["faq_id"])
        chunk_id = f"{faq_id}_chunk_{counts[faq_id]}"
        counts[faq_id] += 1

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
