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
    ) #opens the faq collection


    counts = defaultdict(int)
    ids, documents, metadatas = [], [], []
    # set up empty list to organize data for chromadb

    for chunk in chunks:
        faq_id = str(chunk["faq_id"])
        chunk_id = f"{faq_id}_chunk_{counts[faq_id]}" #creating an unique name for this slice like FAQ001_chunk_0
        counts[faq_id] += 1

        ids.append(chunk_id)#adds the unique ID to the ids list
        documents.append(chunk["text"]) #adds the text slice
        metadatas.append({
            "faq_id": faq_id,
            "question": chunk["question"],
            "answer": chunk["answer"]
        })#adding the original FAQ details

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
#upsert -- insert if 'new', update if already exists