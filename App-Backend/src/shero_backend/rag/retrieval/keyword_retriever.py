import csv

import chromadb

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from shero_backend.config.settings import (
    COLLECTION_NAME, KEYWORD_THRESHOLD, CHROMA_DIR, FAQ_CSV_PATH
)


def keyword_search(query, top_k=5):
    """Search keywords in the shared FAQ vector store."""
    if not query or not query.strip():
        return []

    records = None
    if CHROMA_DIR.is_dir():
        try:
            client = chromadb.PersistentClient(path=str(CHROMA_DIR))
            collection = client.get_collection(name=COLLECTION_NAME)
            records = collection.get(include=["documents", "metadatas"])
        except Exception:
            pass

    indexed = bool(records and records.get("documents"))
    if not indexed:
        if not FAQ_CSV_PATH.is_file():
            return []
        with FAQ_CSV_PATH.open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
        records = {
            "documents": [row["question"] for row in rows],
            "metadatas": [row for row in rows],
            "ids": [row["faq_id"] for row in rows],
        }
    documents = records["documents"]
    metadatas = records["metadatas"]
    ids = records["ids"]

    if not documents:
        return []

    corpus = [
        metadata.get("question") or document
        for document, metadata in zip(documents, metadatas)
    ]

    vectorizer = TfidfVectorizer(
        lowercase=True,
        stop_words="english",
        ngram_range=(1, 2)
    )

    faq_vectors = vectorizer.fit_transform(corpus)
    query_vector = vectorizer.transform([query])

    scores = cosine_similarity(query_vector, faq_vectors)[0]
    ranked_indices = scores.argsort()[::-1][:top_k]

    matches = []

    for index in ranked_indices:
        score = float(scores[index])

        if score >= KEYWORD_THRESHOLD:
            metadata = metadatas[index]

            matches.append({
                "article_id": metadata.get("faq_id", ids[index]),
                "title": metadata.get("question", documents[index]),
                "answer": metadata.get("answer", ""),
                "chunk": (documents[index] if indexed
                          else f"{metadata.get('question', documents[index])}\n{metadata.get('answer', '')}"),
                "similarity": round(score, 3),
                "source": "faq.csv",
                "retrieval_method": "keyword"
            })

    return matches
