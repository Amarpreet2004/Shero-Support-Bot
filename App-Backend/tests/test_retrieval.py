from unittest.mock import patch

from shero_backend.rag.retrieval.hybrid_retriever import hybrid_search


def test_semantic_success():
    semantic_result = [{
        "article_id": "FAQ-001",
        "title": "How long does standard delivery take?",
        "answer": "Standard delivery takes 3 to 5 business days.",
        "similarity": 0.85,
        "retrieval_method": "semantic"
    }]

    with patch(
        "shero_backend.rag.retrieval.hybrid_retriever.semantic_search",
        return_value=semantic_result
    ), patch(
        "shero_backend.rag.retrieval.hybrid_retriever.keyword_search"
    ) as keyword_mock:

        result = hybrid_search("When will my order arrive?")

        assert result["found"] is True
        assert result["retrieval_method"] == "semantic"
        keyword_mock.assert_not_called()


def test_keyword_fallback():
    keyword_result = [{
        "article_id": "FAQ-001",
        "title": "How long does standard delivery take?",
        "answer": "Standard delivery takes 3 to 5 business days.",
        "similarity": 0.75,
        "retrieval_method": "keyword"
    }]

    with patch(
        "shero_backend.rag.retrieval.hybrid_retriever.semantic_search",
        return_value=[]
    ), patch(
        "shero_backend.rag.retrieval.hybrid_retriever.keyword_search",
        return_value=keyword_result
    ):

        result = hybrid_search("standard delivery")

        assert result["found"] is True
        assert result["retrieval_method"] == "keyword"


def test_both_fail():
    with patch(
        "shero_backend.rag.retrieval.hybrid_retriever.semantic_search",
        return_value=[]
    ), patch(
        "shero_backend.rag.retrieval.hybrid_retriever.keyword_search",
        return_value=[]
    ):

        result = hybrid_search("completely unrelated question")

        assert result["found"] is False
        assert "human support" in result["message"].lower()


def test_empty_query():
    result = hybrid_search("")

    assert result["found"] is False
    assert result["message"] == "What would you like to know?"
