from decimal import Decimal
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from shero_backend.agents import graph, nodes, supervisor
from shero_backend.models.order import Order
from shero_backend.models.user import User
from shero_backend.tools.order_lookup import list_orders


def test_list_orders_is_customer_scoped_and_contains_details(monkeypatch):
    engine = create_engine("sqlite:///:memory:")
    User.__table__.create(engine)
    Order.__table__.create(engine)
    sessions = sessionmaker(bind=engine)
    with sessions.begin() as db:
        for identifier in ("one", "two", "empty"):
            db.add(User(id=identifier, name=identifier, email=f"{identifier}@example.com",
                        password_hash="x", role="customer", is_active=True))
        db.flush()
        for identifier in ("one", "two"):
            db.add(Order(order_id=identifier, customer_id=identifier, order_date="2026-01-01",
                         product_sku="SKU", product_name="Mug", quantity=2,
                         unit_price=Decimal("10"), order_total=Decimal("20"),
                         order_status="shipped", estimated_delivery_date="2026-01-05"))

    assert not list_orders(session_factory=sessions)["found"]
    assert list_orders(customer_id="empty", session_factory=sessions) == {"found": True, "orders": []}
    result = list_orders(customer_id="one", session_factory=sessions)
    assert result["orders"] == [{
        "order_id": "one", "product_name": "Mug",
        "order_status": "shipped", "order_date": "2026-01-01",
    }]
    with pytest.raises(PermissionError):
        list_orders(customer_id="unknown", session_factory=sessions)

    monkeypatch.setattr(nodes, "_chat_session_factory", sessions)
    monkeypatch.setattr(nodes, "_allowed_orders", set())
    assert graph.list_orders_node({"customer_id": "one"})["tool_results"][0]["result"]["orders"] == []
    assert graph.format_result({"tool_results": [{"name": "list_orders", "result": result}]})["reply"] == (
        "Order number: one\nProduct name: Mug\nStatus: shipped\nOrdered date: 2026-01-01"
    )
    engine.dispose()


def test_supervisor_routes_listing_to_graph(monkeypatch):
    class FakeLLM:
        def bind_tools(self, tools):
            assert any(tool["function"]["name"] == "list_orders" for tool in tools)
            return self

        def invoke(self, messages):
            return SimpleNamespace(tool_calls=[{"name": "list_orders", "args": {}}])

    monkeypatch.setattr(supervisor, "get_llm", lambda: FakeLLM())
    state = supervisor.supervisor_node({"messages": []})
    assert state["tool_calls"] == [{"name": "list_orders", "arguments": {}}]
    from langgraph.checkpoint.memory import MemorySaver
    chat = graph.build_chat_graph(MemorySaver(), start_review=lambda _: None)
    assert "list_orders" in chat.nodes
