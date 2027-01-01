"""Verify Gemini out-of-scope replies and intent persistence."""
from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import MemorySaver
from sqlalchemy.orm import Session

from shero_backend.agents import graph, supervisor
from shero_backend.agents.prompts import OUT_OF_SCOPE_REPLY, SYSTEM
from shero_backend.models.user import User
from shero_backend.repositories import conversations
from shero_backend.repositories.database import init_db, make_engine
from shero_backend.services.chat_service import handle_message


@pytest.mark.parametrize("response", [
    '{"intent":"unsupported","reply":"Rome."}',
    '```json\n{"intent":"unsupported","reply":"Rome."}\n```',
])
def test_unsupported_is_saved_and_never_answers_question(tmp_path, monkeypatch, response):
    class FakeModel:
        def bind_tools(self, tools):
            return self
        def invoke(self, messages):
            assert "geography trivia" in messages[0]["content"]
            return SimpleNamespace(tool_calls=[], content=response)

    monkeypatch.setattr(supervisor, "get_llm", FakeModel)
    engine = make_engine(tmp_path / "scope.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            db.add(User(id="one", name="one", email="one@example.com", password_hash="x", role="customer", is_active=True))
            db.flush()
            chat = graph.build_chat_graph(MemorySaver(), start_review=lambda _: None)
            output = handle_message(db, "one", "What is the capital of Italy?", graph=chat)
            messages = conversations.list_messages(db, output["conversation_id"])
            assert output["answer"] == OUT_OF_SCOPE_REPLY
            assert output["sources"] == []
            assert messages[0].intent == "unsupported"
            assert messages[1].content == OUT_OF_SCOPE_REPLY
    finally:
        engine.dispose()


def test_unsupported_tool_call_is_blocked(monkeypatch):
    class FakeModel:
        def bind_tools(self, tools):
            return self
        def invoke(self, messages):
            return SimpleNamespace(tool_calls=[{"name": "search_faq", "args": {"query": "capital of Italy", "intent": "unsupported"}}], content="")
    monkeypatch.setattr(supervisor, "get_llm", FakeModel)
    result = supervisor.supervisor_node({"messages": [{"role": "user", "content": "What is the capital of Italy?"}]})
    assert result["route"] == "reply"
    assert result["intent"] == "unsupported"
    assert result["reply"] == OUT_OF_SCOPE_REPLY


def test_scope_prompt_preserves_ambiguous_clarification():
    assert 'use "unknown" and ask' in SYSTEM


@pytest.mark.parametrize("message", ["hi", "hello", "HI!", "Hello."])
def test_simple_greetings_produce_general_welcome(tmp_path, monkeypatch, message):
    class FakeModel:
        def bind_tools(self, tools):
            return self
        def invoke(self, messages):
            assert 'If a greeting accompanies a support question' in messages[0]["content"]
            return SimpleNamespace(tool_calls=[], content='{"intent":"greeting","reply":"Welcome"}')
    monkeypatch.setattr(supervisor, "get_llm", FakeModel)
    engine = make_engine(tmp_path / "greeting.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            db.add(User(id="one", name="one", email="one@example.com", password_hash="x", role="customer", is_active=True))
            db.flush()
            chat = graph.build_chat_graph(MemorySaver(), start_review=lambda _: None)
            output = handle_message(db, "one", message, graph=chat)
            messages = conversations.list_messages(db, output["conversation_id"])
            assert output["answer"] == "Hello! How can I help you today?"
            assert messages[0].intent == "greeting"
            assert output["sources"] == []
    finally:
        engine.dispose()


def test_greeting_with_faq_question_still_routes_to_search(monkeypatch):
    class FakeModel:
        def bind_tools(self, tools):
            return self
        def invoke(self, messages):
            return SimpleNamespace(tool_calls=[{"name": "search_faq", "args": {"query": "return policy", "intent": "faq"}}], content="")
    monkeypatch.setattr(supervisor, "get_llm", FakeModel)
    result = supervisor.supervisor_node({"messages": [{"role": "user", "content": "Hi, what is the return policy?"}]})
    assert result["route"] == "tools"
    assert result["tool_calls"][0]["name"] == "search_faq"
