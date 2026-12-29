"""Search approved FAQ articles using hybrid retrieval."""

from shero_backend.config.settings import TOP_K
from shero_backend.rag.retrieval.hybrid_retriever import hybrid_search


def search_faq(query: str, top_k: int = TOP_K) -> dict:
    return hybrid_search(query, top_k=top_k)
