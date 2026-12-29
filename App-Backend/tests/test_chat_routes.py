"""Conversation route behavior with an isolated SQLite database."""

import pytest
from datetime import datetime, timezone
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from shero_backend.api.main import app
from shero_backend.api.routes.auth import LoginRequest, RegisterRequest, current_user, login, register
from shero_backend.api.routes.chat import (
    ChatRequest, MessageRequest, chat, conversation_messages, conversations,
    send_conversation_message,
)
from shero_backend.repositories.database import init_db, make_engine
from shero_backend.services import chat_service, faq_service


def test_chat_history_and_ownership(tmp_path, monkeypatch):
    """Save source IDs and keep each conversation private to its owner."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    monkeypatch.setattr(chat_service, "answer_faq", lambda question: {
        "answer": f"Approved answer: {question}", "sources": ["FAQ-1", "FAQ-2"],
    })
    engine = make_engine(tmp_path / "chat.db")
    init_db(engine)
    assert {"/chat", "/conversations", "/conversations/{conversation_id}/messages"}.issubset(app.openapi()["paths"])
    try:
        with Session(engine) as db:
            for name in ("alice", "bob"):
                register(RegisterRequest(
                    user_name=name, user_email=f"{name}@example.com", password="secret123",
                ), db)

            def auth_for(name):
                """Create the caller's auth context through the real login code."""
                pair = login(LoginRequest(user_name=name, password="secret123"), db)
                credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=pair["access_token"])
                return current_user(credentials, db)

            alice, bob = auth_for("alice"), auth_for("bob")
            first = chat(ChatRequest(message="Where is my order?"), alice, db)
            conversation_id = first["conversation_id"]
            assert first["sources"] == ["FAQ-1", "FAQ-2"]
            assert [item["id"] for item in conversations(alice, db)] == [conversation_id]
            created_at = conversations(alice, db)[0]["created_at"]
            utc_now = datetime.now(timezone.utc).replace(tzinfo=None)
            assert abs((utc_now - created_at).total_seconds()) < 30
            assert conversations(bob, db) == []

            second = send_conversation_message(conversation_id, MessageRequest(message="And returns?"), alice, db)
            assert second["conversation_id"] == conversation_id
            history = conversation_messages(conversation_id, alice, db)
            assert [item["sender"] for item in history] == ["customer", "assistant", "customer", "assistant"]
            assert history[1]["sources"] == ["FAQ-1", "FAQ-2"]
            assert history[3]["sources"] == ["FAQ-1", "FAQ-2"]

            with pytest.raises(HTTPException) as denied:
                conversation_messages(conversation_id, bob, db)
            assert denied.value.status_code == 404
            with pytest.raises(HTTPException) as denied:
                send_conversation_message(conversation_id, MessageRequest(message="Hi"), bob, db)
            assert denied.value.status_code == 404
    finally:
        engine.dispose()


def test_faq_answer_uses_retriever_source_ids(monkeypatch):
    """Return a cited FAQ answer and handle an unavailable index."""
    monkeypatch.setattr(faq_service, "hybrid_search", lambda query, top_k: {
        "found": True,
        "matches": [{"article_id": "FAQ-7", "title": "Returns", "answer": "Return within 30 days."}],
    })
    monkeypatch.setattr(faq_service, "_get_llm", lambda: (_ for _ in ()).throw(RuntimeError("offline")))
    assert faq_service.answer_faq("Can I return it?") == {
        "answer": "Return within 30 days.", "sources": ["FAQ-7"],
    }
    monkeypatch.setattr(faq_service, "hybrid_search", lambda query, top_k: (_ for _ in ()).throw(RuntimeError("no index")))
    assert faq_service.answer_faq("Can I return it?")["sources"] == []
