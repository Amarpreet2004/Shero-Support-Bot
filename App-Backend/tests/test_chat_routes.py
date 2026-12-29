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


def test_chat_history_and_ownership(tmp_path, monkeypatch):
    """Save source IDs and keep each conversation private to its owner."""
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-with-at-least-thirty-two-characters")
    class FakeGraph:
        def invoke(self, state, config):
            return {
                "reply": f"Approved answer: {state['messages'][-1]['content']}",
                "tool_result": {"matches": [
                    {"article_id": "FAQ-1"}, {"article_id": "FAQ-2"},
                ]},
            }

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
