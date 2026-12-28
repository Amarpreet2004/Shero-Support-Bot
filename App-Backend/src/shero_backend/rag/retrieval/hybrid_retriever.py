from shero_backend.config.settings import TOP_K
from shero_backend.rag.retrieval.semantic_retriever import semantic_search
from shero_backend.rag.retrieval.keyword_retriever import keyword_search


def hybrid_search(query, top_k=TOP_K):
    """Semantic search first, followed by keyword fallback."""

    if not query or not query.strip():
        return {
            "found": False,
            "message": "What would you like to know?"
        }

    semantic_matches = semantic_search(query, top_k)

    if semantic_matches:
        return {
            "found": True,
            **semantic_matches[0],
            "matches": semantic_matches
        }

    keyword_matches = keyword_search(query, top_k)

    if keyword_matches:
        return {
            "found": True,
            **keyword_matches[0],
            "matches": keyword_matches
        }

    return {
        "found": False,
        "message": (
            "I couldn't find an approved answer. "
            "Would you like human support?"
        )
    }