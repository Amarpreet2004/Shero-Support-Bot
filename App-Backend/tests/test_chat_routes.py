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
from shero_backend.services import chat_service


def test_review_graph_starts_with_streamed_updates(monkeypatch):
    """Consume review graph updates instead of invoking the graph."""
    calls = []

    class FakeReviewGraph:
        def stream(self, state, *, config, stream_mode):
            calls.append((state, config, stream_mode))
            yield {"__interrupt__": "waiting for reviewer"}

        def invoke(self, *args, **kwargs):
            raise AssertionError("Graph invoke should not be used")

    monkeypatch.setattr(chat_service, "build_review_graph", lambda checkpointer: FakeReviewGraph())
    monkeypatch.setattr(chat_service, "build_chat_graph", lambda checkpointer, start_review: start_review)
    start_review = chat_service._get_chat_graph.__wrapped__()
    start_review("tkt_123")
    assert calls == [({"ticket_id": "tkt_123"}, {"configurable": {"thread_id": "tkt_123"}}, "updates")]


def test_chat_history_and_ownership(tmp_path, monkeypatch):
    """Save FAQ citations and keep each conversation private to its owner."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    class FakeGraph:
        def stream(self, state, config, stream_mode):
            yield {"format_result": {
                "reply": f"Approved answer: {state['messages'][-1]['content']}",
                "tool_results": [
                    {"name": "search_faq", "result": {"matches": [{"article_id": "FAQ-1", "answer": "Return within seven days.", "similarity": 0.85}]}},
                    {"name": "search_faq", "result": {"matches": [{"article_id": "FAQ-2", "answer": "Keep the packaging."}]}},
                ],
            }}

    monkeypatch.setattr(chat_service, "_get_chat_graph", lambda: FakeGraph())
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
            first = chat(ChatRequest(message="Where is my order?", stream=False), alice, db)
            conversation_id = first["conversation_id"]
            expected_sources = [
                {"id": "FAQ-1", "text": "Return within seven days.", "similarity": 0.85},
                {"id": "FAQ-2", "text": "Keep the packaging.", "similarity": None},
            ]
            assert first["sources"] == expected_sources
            assert [item["id"] for item in conversations(alice, db)] == [conversation_id]
            created_at = conversations(alice, db)[0]["created_at"]
            utc_now = datetime.now(timezone.utc).replace(tzinfo=None)
            assert abs((utc_now - created_at).total_seconds()) < 30
            assert conversations(bob, db) == []

            second = send_conversation_message(conversation_id, MessageRequest(message="And returns?", stream=False), alice, db)
            assert second["conversation_id"] == conversation_id
            history = conversation_messages(conversation_id, alice, db)
            assert [item["sender"] for item in history] == ["customer", "assistant", "customer", "assistant"]
            assert history[1]["sources"] == expected_sources
            assert history[3]["sources"] == expected_sources

            with pytest.raises(HTTPException) as denied:
                conversation_messages(conversation_id, bob, db)
            assert denied.value.status_code == 404
            with pytest.raises(HTTPException) as denied:
                send_conversation_message(conversation_id, MessageRequest(message="Hi", stream=False), bob, db)
            assert denied.value.status_code == 404
    finally:
        engine.dispose()
