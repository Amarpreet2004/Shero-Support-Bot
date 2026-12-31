"""Safety and grounding at the backend boundary."""

from types import SimpleNamespace

import pytest
from shero_backend.agents.nodes import _format_result
from shero_backend.rag.retrieval import hybrid_retriever
from shero_backend.repositories.database import init_db, make_engine
from shero_backend.services.safety import needs_handoff, redact


@pytest.mark.parametrize("message,secret", [
    ("My OTP is 123456", "123456"),
    ("My password is testpass123", "testpass123"),
    ("Email me at person@example.com", "person@example.com"),
    ("My phone is +91 98765 43210", "98765"),
    ("Card number: 4111 1111 1111 1111", "4111"),
])
def test_redaction(message, secret):
    masked, changed = redact(message)
    assert changed and secret not in masked


def test_redaction_preserves_order_and_delivery_date():
    assert redact("ORD-0001 arrives on 2026-01-10.") == ("ORD-0001 arrives on 2026-01-10.", False)


@pytest.mark.parametrize("message", ["I will sue you", "I have a payment dispute", "This product is unsafe"])
def test_immediate_handoff(message):
    assert needs_handoff(message, [])


def test_repeated_dissatisfaction():
    previous = [SimpleNamespace(sender="customer", content="I am frustrated")]
    assert needs_handoff("Still not resolved", previous)
    assert not needs_handoff("I am frustrated", [])


def test_faq_threshold_and_citation(monkeypatch):
    match = {"article_id": "FAQ-1", "title": "Returns", "answer": "Within 7 days", "source": "faq.csv", "similarity": 0.69}
    monkeypatch.setattr(hybrid_retriever, "semantic_search", lambda *a: [match])
    monkeypatch.setattr(hybrid_retriever, "keyword_search", lambda *a: [])
    assert not hybrid_retriever.hybrid_search("returns")["found"]
    match["similarity"] = 0.70
    result = hybrid_retriever.hybrid_search("returns")
    reply = _format_result({"tool_results": [{"name": "search_faq", "result": result}]})["reply"]
    assert "Within 7 days" in reply and "FAQ-1" in reply and "Returns" in reply and "0.700" in reply


def test_two_failures_include_mixed_results():
    miss = {"name": "lookup_order", "result": {"found": False, "message": "Not found."}}
    success = {"name": "search_faq", "result": {"found": True, "matches": [
        {"article_id": "FAQ-1", "title": "Returns", "answer": "Within 7 days", "source": "faq.csv", "similarity": 0.8}]}}
    first = _format_result({"tool_results": [miss, success], "failures": 0})
    second = _format_result({"tool_results": [miss, success], "failures": first["failures"]})
    assert first["failures"] == 1 and second["failures"] == 2
    assert "human support" in second["reply"].lower()


def test_new_database_contains_current_columns(tmp_path):
    engine = make_engine(tmp_path / "fresh.db")
    init_db(engine)
    with engine.connect() as connection:
        for table, expected in (("conversations", {"graph_state", "failures"}),
                                ("messages", {"outcome", "response_seconds"}),
                                ("orders", {"last_event"})):
            columns = {row[1] for row in connection.exec_driver_sql(f"PRAGMA table_info({table})")}
            assert expected <= columns
    engine.dispose()
