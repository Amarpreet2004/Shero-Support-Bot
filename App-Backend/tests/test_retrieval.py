from unittest.mock import patch

from shero_backend.rag.retrieval.hybrid_retriever import hybrid_search
from shero_backend.rag.retrieval import keyword_retriever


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


def test_configured_threshold_boundaries():
    def match(score):
        return {"article_id": "FAQ-1", "title": "Title", "answer": "Answer", "similarity": score}

    with patch("shero_backend.rag.retrieval.hybrid_retriever.semantic_search", return_value=[match(0.69)]), patch(
        "shero_backend.rag.retrieval.hybrid_retriever.keyword_search", return_value=[match(0.39), match(0.40)]
    ):
        result = hybrid_search("question")
        assert [item["similarity"] for item in result["matches"]] == [0.40]

    with patch("shero_backend.rag.retrieval.hybrid_retriever.semantic_search", return_value=[match(0.70)]), patch(
        "shero_backend.rag.retrieval.hybrid_retriever.keyword_search"
    ) as keyword_mock:
        assert hybrid_search("question")["found"] is True
        keyword_mock.assert_not_called()


def test_gemini_failure_uses_tfidf_without_vector_index(tmp_path, monkeypatch):
    """Search the local FAQ CSV when Gemini and Chroma are unavailable."""
    faq = tmp_path / "faq.csv"
    faq.write_text(
        "faq_id,question,answer\nFAQ-1,How long does delivery take?,Delivery takes three days.\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(keyword_retriever, "FAQ_CSV_PATH", faq)
    monkeypatch.setattr(keyword_retriever, "CHROMA_DIR", tmp_path / "missing-index")
    with patch(
        "shero_backend.rag.retrieval.hybrid_retriever.semantic_search",
        side_effect=ConnectionError("Gemini unavailable"),
    ):
        result = hybrid_search("delivery time")
    assert result["found"] is True
    assert result["article_id"] == "FAQ-1"
    assert result["answer"] == "Delivery takes three days."
    assert result["retrieval_method"] == "keyword"
