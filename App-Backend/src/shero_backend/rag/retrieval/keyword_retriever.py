import chromadb

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from shero_backend.config.settings import (
    COLLECTION_NAME, KEYWORD_THRESHOLD
)
from shero_backend.rag.ingestion.index_store import active_index_dir


def keyword_search(query, top_k=5):
    """Search keywords in the activated FAQ index."""
    if not query or not query.strip():
        return []

    index_dir = active_index_dir()
    if index_dir is None:
        return []

    client = chromadb.PersistentClient(path=str(index_dir))
    collection = client.get_collection(name=COLLECTION_NAME)

    records = collection.get(include=["documents", "metadatas"])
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
                "similarity": round(score, 3),
                "source": "faq.csv",
                "retrieval_method": "keyword"
            })

    return matches
