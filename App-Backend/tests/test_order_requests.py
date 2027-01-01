from types import SimpleNamespace

import pytest
from sqlalchemy.orm import Session

from shero_backend.agents import supervisor
from shero_backend.fallbacks import chat
from shero_backend.models.user import User
from shero_backend.repositories.database import init_db, make_engine
from shero_backend.services.chat_service import handle_message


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


def test_supervisor_receives_order_ambiguity_instructions(monkeypatch):
    captured = []

    class FakeModel:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            captured.extend(messages)
            return SimpleNamespace(tool_calls=[], content='{"intent":"order_status","reply":"Please provide your order number."}')

    monkeypatch.setattr(supervisor, "get_llm", FakeModel)
    result = supervisor.supervisor_node({"messages": [{"role": "user", "content": "Where is my order?"}]})
    assert "order number" in result["reply"]
    assert '"what is the order status?"' in captured[0]["content"]
    assert "Do not call list_orders or lookup_order" in captured[0]["content"]


@pytest.mark.parametrize("message", ["Where is my order?", "Show my fifth order", "Show my latest order", "List my orders"])
def test_order_messages_reach_graph(tmp_path, message):
    class FakeGraph:
        def stream(self, state, **kwargs):
            assert state["messages"][-1]["content"] == message
            yield {"supervisor": {"reply": "Please clarify your order.", "intent": "order_status"}}

    engine = make_engine(tmp_path / "orders.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            db.add(User(id="one", name="one", email="one@example.com", password_hash="x", role="customer", is_active=True))
            db.flush()
            result = handle_message(db, "one", message, graph=FakeGraph())
            assert result["answer"] == "Please clarify your order."
    finally:
        engine.dispose()
