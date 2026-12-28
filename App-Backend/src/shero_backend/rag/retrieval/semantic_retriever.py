import chromadb

from shero_backend.config.settings import (
    COLLECTION_NAME, SEMANTIC_THRESHOLD
)
from shero_backend.rag.ingestion.embeddings import embed_texts
from shero_backend.rag.ingestion.index_store import active_index_dir


def semantic_search(query, top_k=5):
    """Search only the activated FAQ index."""
    if not query or not query.strip():
        return []

    index_dir = active_index_dir()
    if index_dir is None:
        return []

    client = chromadb.PersistentClient(path=str(index_dir))
    collection = client.get_collection(name=COLLECTION_NAME)

    if collection.count() == 0:
        return []

    query_vector = embed_texts(
        [query], task_type="RETRIEVAL_QUERY"
    )[0]

    results = collection.query(
        query_embeddings=[query_vector],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"]
    )

    matches = []

    for chunk_id, document, metadata, distance in zip(
        results["ids"][0],
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0]
    ):
        score = max(0.0, min(1.0, 1.0 - distance))

        if score >= SEMANTIC_THRESHOLD:
            matches.append({
                "article_id": metadata.get("faq_id", chunk_id),
                "title": metadata.get("question", document),
                "answer": metadata.get("answer", ""),
                "similarity": round(score, 3),
                "source": "faq.csv",
                "retrieval_method": "semantic"
            })

    return matches
