from types import SimpleNamespace

import pytest
from sqlalchemy.orm import Session

from shero_backend.agents import supervisor
from shero_backend.fallbacks import chat
from shero_backend.models.user import User
from shero_backend.repositories.database import init_db, make_engine
from shero_backend.services.chat_service import handle_message
from shero_backend.services.order_requests import asks_for_unidentified_order, requests_order_list


@pytest.mark.parametrize("message", ["Where is my order?", "Track my package", "What's the status of my latest order?"])
def test_specific_order_without_id_requires_id(message):
    assert asks_for_unidentified_order(message)
    assert not requests_order_list(message)


@pytest.mark.parametrize("message", ["List my orders", "Show me my orders", "My order history", "show all my purchases"])
def test_explicit_order_lists(message):
    assert requests_order_list(message)
    assert not asks_for_unidentified_order(message)


def test_fallback_asks_for_id_without_querying_orders(monkeypatch):
    monkeypatch.setattr(chat, "classify_intent", lambda _: "orders")
    monkeypatch.setattr(chat, "list_customer_orders", lambda *_: pytest.fail("unexpected order listing"))
    monkeypatch.setattr(chat, "get_customer_order", lambda *_: pytest.fail("unexpected order lookup"))
    result = chat.reply(None, "customer", "Where is my order?")
    assert "order ID" in result["answer"]
    assert "orders" not in result["fallback"]


def test_fallback_lists_only_when_requested(monkeypatch):
    calls = []
    monkeypatch.setattr(chat, "list_customer_orders", lambda *args: calls.append(args) or [])
    result = chat.reply(None, "customer", "Show my orders")
    assert result["fallback"]["order_list"] is True
    assert calls == [(None, "customer")]


def test_model_cannot_list_orders_without_explicit_request(monkeypatch):
    class FakeModel:
        def bind_tools(self, tools):
            return self
        def invoke(self, messages):
            return SimpleNamespace(tool_calls=[{"name": "list_orders", "args": {"intent": "order_status"}}])
    monkeypatch.setattr(supervisor, "get_llm", FakeModel)
    result = supervisor.supervisor_node({"messages": [{"role": "user", "content": "What happened to the order?"}]})
    assert result["route"] == "reply"
    assert "order ID" in result["reply"]
    listed = supervisor.supervisor_node({"messages": [{"role": "user", "content": "List my orders"}]})
    assert listed["tool_calls"][0]["name"] == "list_orders"


def test_model_cannot_invent_order_id(monkeypatch):
    class FakeModel:
        def bind_tools(self, tools):
            return self
        def invoke(self, messages):
            return SimpleNamespace(tool_calls=[{"name": "lookup_order", "args": {"order_id": "ORD-123", "intent": "order_status"}}])
    monkeypatch.setattr(supervisor, "get_llm", FakeModel)
    missing = supervisor.supervisor_node({"messages": [{"role": "user", "content": "Check the order"}]})
    assert missing["route"] == "reply"
    assert "order ID" in missing["reply"]
    supplied = supervisor.supervisor_node({"messages": [{"role": "user", "content": "Check ORD-123"}]})
    assert supplied["tool_calls"][0]["name"] == "lookup_order"


def test_chat_asks_for_order_id_without_calling_graph(tmp_path):
    class UnexpectedGraph:
        def stream(self, *args, **kwargs):
            pytest.fail("specific order without ID must not call the model")
    engine = make_engine(tmp_path / "orders.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            db.add(User(id="one", name="one", email="one@example.com", password_hash="x", role="customer", is_active=True))
            db.flush()
            result = handle_message(db, "one", "Where is my order?", graph=UnexpectedGraph())
            assert "order ID" in result["answer"]
            assert not result["sources"]
    finally:
        engine.dispose()
