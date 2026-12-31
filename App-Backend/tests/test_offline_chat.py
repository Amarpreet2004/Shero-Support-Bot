"""Exercise local fallback through chat persistence without external model calls."""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import MemorySaver
from shero_backend.agents import graph, supervisor
from shero_backend.models.order import Order
from shero_backend.models.ticket import Ticket
from shero_backend.models.user import User
from shero_backend.fallbacks.classifier import classify
from shero_backend.rag.retrieval import keyword_retriever
from shero_backend.repositories import conversations
from shero_backend.repositories.database import init_db, make_engine
from shero_backend.services import chat_service
from shero_backend.services.chat_service import handle_message
from sqlalchemy.orm import Session


@pytest.fixture
def offline(tmp_path, monkeypatch):
    engine = make_engine(tmp_path / "offline.db")
    init_db(engine)
    faq = tmp_path / "faq.csv"
    faq.write_text("faq_id,question,answer\nFAQ-1,What is your return policy?,Return within seven days.\n", encoding="utf-8")
    monkeypatch.setattr(keyword_retriever, "FAQ_CSV_PATH", faq)
    monkeypatch.setattr(keyword_retriever, "CHROMA_DIR", tmp_path / "missing")
    monkeypatch.setattr("shero_backend.rag.retrieval.semantic_retriever.embed_texts",
                        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("offline requested embeddings")))
    monkeypatch.setattr(supervisor, "get_llm", lambda: (_ for _ in ()).throw(ConnectionError("unavailable")))
    with Session(engine) as db:
        db.add_all([
            User(id="alice", name="Alice", email="alice@example.com", password_hash="x", role="customer", is_active=True),
            User(id="bob", name="Bob", email="bob@example.com", password_hash="x", role="customer", is_active=True),
        ])
        db.flush()
        db.add_all([
            Order(order_id="ORD-0001", customer_id="alice", order_date="2026-01-01", product_sku="A",
                  product_name="Mug", quantity=1, unit_price=Decimal(10), order_total=Decimal(10),
                  order_status="shipped", estimated_delivery_date="2026-01-05", last_event="Dispatched"),
            Order(order_id="ORD-0002", customer_id="bob", order_date="2026-01-01", product_sku="B",
                  product_name="Secret", quantity=1, unit_price=Decimal(10), order_total=Decimal(10),
                  order_status="delivered"),
        ])
        db.commit()
        yield db, lambda: graph.build_chat_graph(MemorySaver(), start_review=lambda _: None)
    engine.dispose()


def send(db, chat, message, conversation_id=None):
    result = handle_message(db, "alice", message, conversation_id, graph=chat)
    db.commit()
    return result


@pytest.mark.parametrize(("text", "intent"), [
    ("hello", "greeting"), ("show my orders", "order_status"),
    ("where is my order?", "order_status"), ("ORD-0001", "order_status"),
    ("my item arrived damaged", "complaint"), ("I need a human agent", "human_handoff"),
    ("my order arrived damaged", "complaint"),
    ("what is the return policy?", "faq"),
])
def test_intent_classification(text, intent):
    assert classify(text) == intent


def test_faq_fallback_is_local_and_records_mode(offline):
    db, new_graph = offline
    response = send(db, new_graph(), "What is your return policy?")
    assert response["mode"] == "offline"
    assert "Return within seven days" in response["answer"]
    assert response["sources"][0]["id"] == "FAQ-1"
    messages = conversations.list_messages(db, response["conversation_id"])
    assert messages[0].intent == "faq" and '"mode": "offline"' in messages[1].thinking_json


def test_forced_offline_never_invokes_graph(offline, monkeypatch):
    db, _ = offline
    monkeypatch.setattr(chat_service, "SUPPORT_MODE", "offline")
    class ForbiddenGraph:
        def stream(self, *args, **kwargs):
            raise AssertionError("Offline mode must not invoke the LLM graph")
    events = list(chat_service.handle_message_stream(db, "alice", "What is your return policy?", graph=ForbiddenGraph()))
    assert events[-1]["event"] == "completed" and events[-1]["mode"] == "offline"
    assert events[-1]["sources"][0]["id"] == "FAQ-1"


def test_order_followup_survives_restart_and_enforces_ownership(offline):
    db, new_graph = offline
    first = send(db, new_graph(), "Where is my order?")
    assert "order ID" in first["answer"]
    cid = first["conversation_id"]
    denied = send(db, new_graph(), "ORD-0002", cid)
    assert "couldn't find" in denied["answer"] and "Secret" not in denied["answer"]
    answer = send(db, new_graph(), "ORD-0001", cid)
    assert "shipped" in answer["answer"] and "Dispatched" in answer["answer"]


def test_auto_mode_retries_supervisor_after_an_independent_fallback(offline, monkeypatch):
    db, new_graph = offline
    first = send(db, new_graph(), "What is your return policy?")
    assert first["mode"] == "offline"
    class OnlineModel:
        def bind_tools(self, tools):
            return self
        def invoke(self, messages):
            return SimpleNamespace(tool_calls=[], content='{"intent":"greeting","reply":"Hello"}')
    monkeypatch.setattr(supervisor, "get_llm", OnlineModel)
    next_turn = send(db, new_graph(), "Hello", first["conversation_id"])
    assert next_turn["mode"] == "supervisor"
    assert next_turn["answer"].startswith("Hello")


def test_order_list_and_unknown_faq(offline):
    db, new_graph = offline
    listing = send(db, new_graph(), "Show my orders")
    assert "ORD-0001" in listing["answer"] and "ORD-0002" not in listing["answer"]
    missing = send(db, new_graph(), "How do I build a spaceship?")
    assert "couldn't find an approved answer" in missing["answer"].lower()


def test_offline_ticket_requires_confirmation_and_persists_state(offline):
    db, new_graph = offline
    first = send(db, new_graph(), "My item arrived damaged")
    cid = first["conversation_id"]
    assert "contact channel" in first["answer"]
    second = send(db, new_graph(), "chat", cid)
    assert "yes to submit" in second["answer"]
    assert db.query(Ticket).count() == 0
    third = send(db, new_graph(), "yes", cid)
    assert "human review" in third["answer"] and db.query(Ticket).count() == 1
    assert db.query(Ticket).one().customer_id == "alice"


def test_offline_ticket_cancellation_does_not_create_ticket(offline):
    db, new_graph = offline
    first = send(db, new_graph(), "I want a human agent")
    cid = first["conversation_id"]
    send(db, new_graph(), "The item is damaged", cid)
    send(db, new_graph(), "email", cid)
    response = send(db, new_graph(), "no", cid)
    assert "cancelled" in response["answer"].lower() and db.query(Ticket).count() == 0


def test_ticket_offer_and_safety_message_can_continue_offline(offline):
    db, new_graph = offline
    first = send(db, new_graph(), "What about a spaceship?")
    cid = first["conversation_id"]
    second = send(db, new_graph(), "yes", cid)
    assert "describe the issue" in second["answer"]
    third = send(db, new_graph(), "The product is unsafe", cid)
    assert "human review" in third["answer"] and "contact channel" in third["answer"]
    fourth = send(db, new_graph(), "chat", cid)
    assert "yes to submit" in fourth["answer"]


def test_customer_can_leave_pending_order_for_human_support(offline):
    db, new_graph = offline
    first = send(db, new_graph(), "Where is my order?")
    second = send(db, new_graph(), "I need a human agent", first["conversation_id"])
    assert "describe the issue" in second["answer"]


def test_issue_and_channel_in_one_message_prepare_confirmation(offline):
    db, new_graph = offline
    response = send(db, new_graph(), "My item is damaged, please contact me by chat")
    assert "yes to submit" in response["answer"]
    assert db.query(Ticket).count() == 0
