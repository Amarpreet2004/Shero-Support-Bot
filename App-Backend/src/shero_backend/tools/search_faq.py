"""Search approved FAQ articles in Chroma using Gemini embeddings."""

import os

import chromadb
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from shero_backend.config.paths import BACKEND_DIR

DATA = BACKEND_DIR / "data"
CHROMA_DIR = DATA / "chroma"
COLLECTION_NAME = "shero-faq-gemini"
EMBEDDING_MODEL = "models/gemini-embedding-001"
MIN_SIMILARITY = 0.40


def search_faq(query: str, top_k: int = 5) -> dict:
    if not query.strip():
        return {"found": False, "message": "What would you like to know?"}

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=None,
        configuration={"hnsw": {"space": "cosine"}},
    )

    miss = {
        "found": False,
        "message": "I couldn't find an approved answer. Would you like human support?",
    }
    if collection.count() == 0:
        return miss

    api_key = (
        os.getenv("GOOGLE_API_KEY", "").strip()
        or os.getenv("SUPPORT_LLM_API_KEY", "").strip()
    )
    if not api_key:
        raise ValueError("Missing Google API key for Gemini embeddings.")

    embeddings = GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL,
        google_api_key=api_key,
    )
    query_vector = embeddings.embed_query(query)

    results = collection.query(
        query_embeddings=[query_vector],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    matches = []
    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for article_id, question, metadata, distance in zip(
        ids, documents, metadatas, distances
    ):
        score = min(1.0, 1.0 - distance)
        if score >= MIN_SIMILARITY:
            matches.append(
                {
                    "article_id": article_id,
                    "title": question,
                    "answer": metadata["answer"],
                    "similarity": round(score, 3),
                    "source": "faq.csv",
                }
            )

    if not matches:
        return miss

    return {"found": True, **matches[0], "matches": matches}
