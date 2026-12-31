from types import SimpleNamespace

import pytest

from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy.orm import Session

from shero_backend.agents import graph, nodes, supervisor
from shero_backend.config.genai import ModelUnavailable
from shero_backend.fallbacks import chat as offline_chat
from shero_backend.models.user import User
from shero_backend.repositories import conversations
from shero_backend.repositories.database import init_db, make_engine
from shero_backend.services.chat_service import handle_message
from shero_backend.api.routes.chat import _message_response


@pytest.mark.parametrize("model_reply", [
    "You can request a return within seven days.",
    '{"intent": "faq", "reply": "You can request a return within seven days."}',
    '```json\n{"intent": "faq", "reply": "You can request a return within seven days."}\n```',
])
def test_faq_supervisor_response_is_used_and_full_chunk_is_saved(tmp_path, monkeypatch, model_reply):
    class Model:
        def bind_tools(self, tools):
            return self
        def invoke(self, messages):
            if any("Tool results so far" in m.get("content", "") for m in messages):
                return SimpleNamespace(tool_calls=[], content=model_reply)
            return SimpleNamespace(tool_calls=[{"name": "search_faq", "args": {"query": "return policy", "intent": "faq"}}], content="")
    monkeypatch.setattr(supervisor, "get_llm", Model)
    chunk = "What is the return policy?\nEligible items can be returned within seven days."
    monkeypatch.setattr(nodes, "search_faq", lambda query: {"found": True, "matches": [{
        "article_id": "FAQ-1", "title": "Return policy", "answer": "Eligible items can be returned within seven days.",
        "chunk": chunk, "source": "faq.csv", "similarity": 0.9,
    }]})
    engine = make_engine(tmp_path / "faq.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            db.add(User(id="one", name="one", email="one@example.com", password_hash="x", role="customer", is_active=True))
            db.flush()
            chat_graph = graph.build_chat_graph(MemorySaver(), start_review=lambda _: None)
            result = handle_message(db, "one", "What is the return policy?", graph=chat_graph)
            assert result["answer"] == "You can request a return within seven days."
            assert result["sources"][0]["text"] == chunk
            saved = conversations.list_messages(db, result["conversation_id"])[-1]
            assert saved.content == "You can request a return within seven days."
            assert _message_response(saved)["sources"] == result["sources"]
    finally:
        engine.dispose()


def test_faq_offline_returns_chunks_without_model(monkeypatch):
    monkeypatch.setattr(offline_chat, "classify_intent", lambda _: "faq")
    monkeypatch.setattr(offline_chat, "keyword_search", lambda query, top_k: [{
        "article_id": "FAQ-1", "answer": "Within seven days.",
        "chunk": "Return policy?\nWithin seven days.", "similarity": 0.8,
    }])
    result = offline_chat.reply(None, "one", "What is the return policy?")
    assert "Within seven days." in result["answer"]
    assert result["sources"][0]["text"] == "Return policy?\nWithin seven days."
    assert result["fallback"]["mode"] == "fallback"


def test_model_failure_after_faq_retrieval_switches_to_offline(tmp_path, monkeypatch):
    class Model:
        def bind_tools(self, tools):
            return self
        def invoke(self, messages):
            if any("Tool results so far" in m.get("content", "") for m in messages):
                raise ModelUnavailable("offline")
            return SimpleNamespace(tool_calls=[{"name": "search_faq", "args": {"query": "returns", "intent": "faq"}}], content="")
    monkeypatch.setattr(supervisor, "get_llm", Model)
    monkeypatch.setattr(nodes, "search_faq", lambda query: {"found": True, "matches": [{"article_id": "F", "answer": "Online answer"}]})
    monkeypatch.setattr(offline_chat, "classify_intent", lambda _: "faq")
    monkeypatch.setattr(offline_chat, "keyword_search", lambda query, top_k: [{"article_id": "F2", "answer": "Offline answer", "similarity": 0.9}])
    engine = make_engine(tmp_path / "failure.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            db.add(User(id="one", name="one", email="one@example.com", password_hash="x", role="customer", is_active=True))
            db.flush()
            result = handle_message(db, "one", "What is the return policy?", graph=graph.build_chat_graph(MemorySaver(), start_review=lambda _: None))
            assert result["mode"] == "offline"
            assert "Offline answer" in result["answer"]
            assert result["sources"][0]["id"] == "F2"
    finally:
        engine.dispose()
