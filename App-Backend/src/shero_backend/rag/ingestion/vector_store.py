import chromadb
from collections import defaultdict

from shero_backend.config.settings import CHROMA_DIR, COLLECTION_NAME


def upsert_chunks(chunks, embeddings, index_dir=CHROMA_DIR, *, replace=False):
    """Store FAQ chunks; optionally remove chunks missing from the new CSV."""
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

    if replace and not ids:
        raise ValueError("Cannot replace the FAQ index with an empty dataset")
    if ids:
        collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas
        )

    if replace:
        old_ids = set(collection.get(include=[])["ids"]) - set(ids)
        if old_ids:
            collection.delete(ids=list(old_ids))

    return {
        "collection": collection.name,
        "indexed": len(ids),
        "total": collection.count()
    }
