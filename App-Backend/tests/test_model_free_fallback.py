"""Check retries and the model-free customer chat path."""

from decimal import Decimal
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy.orm import Session
from langgraph.checkpoint.memory import MemorySaver

from shero_backend.api.routes.tickets import CreateTicketRequest, create_ticket
from shero_backend.config import genai
from shero_backend.agents import graph, supervisor
from shero_backend.agents import nodes
from shero_backend.models.conversation import Message
from shero_backend.fallbacks import chat as fallback_chat
from shero_backend.fallbacks.greetings import GREETING_RESPONSES, greeting_reply
from shero_backend.fallbacks.handler import handle_turn
from shero_backend.fallbacks import preprocess as preprocess_module
from shero_backend.fallbacks.vocabulary import INTENT_VOCABULARY, load_vocabulary
from shero_backend.models.order import Order
from shero_backend.models.user import User
from shero_backend.repositories.conversations import list_messages
from shero_backend.repositories.database import init_db, make_engine
from shero_backend.services.chat_service import handle_message


def test_gemini_retries_only_transient_errors_and_can_recover(monkeypatch):
    """Use three timed attempts for transient errors and one for permanent ones."""
    calls, delays = [], []

    class FakeModel:
        def __init__(self, **options):
            calls.append(options)

        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            if len(calls) <= 3:
                raise httpx.TimeoutException("temporary")
            return "recovered"

    monkeypatch.setattr(genai, "ChatGoogleGenerativeAI", FakeModel)
    monkeypatch.setattr(genai.time, "sleep", delays.append)
    with pytest.raises(genai.ModelUnavailable):
        genai.get_llm().bind_tools([]).invoke([])
    assert len(calls) == 3
    assert delays == [0.25, 0.25]
    assert all(call["timeout"] == 12 and call["max_retries"] == 0 for call in calls)
    assert genai.get_llm().invoke([]) == "recovered"

    permanent_calls = []

    def permanent_model(**options):
        """Count a permanent failure without contacting Gemini."""
        permanent_calls.append(options)
        return SimpleNamespace(invoke=lambda messages: (_ for _ in ()).throw(ValueError("permanent")))

    monkeypatch.setattr(genai, "ChatGoogleGenerativeAI", permanent_model)
    with pytest.raises(genai.ModelUnavailable):
        genai.get_llm().invoke([])
    assert len(permanent_calls) == 1
    assert delays == [0.25, 0.25]


def test_model_free_chat_orders_faq_and_ticket(tmp_path, monkeypatch):
    """Persist fallback answers, scope orders, and attach all turns to a ticket."""
    monkeypatch.setattr(preprocess_module, "_nlp", lambda: None)
    monkeypatch.setattr(fallback_chat, "keyword_search", lambda query, top_k: [{
        "article_id": "FAQ-1", "answer": "Keep the receipt.", "similarity": 0.82,
    }])

    class OfflineGraph:
        def stream(self, *args, **kwargs):
            raise genai.ModelUnavailable("offline")
            yield

    engine = make_engine(tmp_path / "fallback.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            db.add_all([
                User(id="one", name="one", email="one@example.com", password_hash="x", role="customer", is_active=True),
                User(id="two", name="two", email="two@example.com", password_hash="x", role="customer", is_active=True),
            ])
            db.flush()
            for identifier, owner in (("ORD-0001", "one"), ("ORD-0002", "two")):
                db.add(Order(order_id=identifier, customer_id=owner, order_date="2026-01-01",
                             product_sku="SKU", product_name="Mug", quantity=2,
                             unit_price=Decimal("10"), order_total=Decimal("20"), order_status="shipped"))
            db.flush()
            greeting = handle_message(db, "one", "Hello", graph=OfflineGraph())
            conversation_id = greeting["conversation_id"]
            assert greeting["answer"] in GREETING_RESPONSES
            assert greeting["fallback"]["intent"] == "greetings"

            specific = handle_message(db, "one", "Where is order ORD-0001?", conversation_id, graph=OfflineGraph())
            assert specific["fallback"]["orders"][0]["order_total"] == "20"
            assert specific["fallback"]["orders"][0]["estimated_delivery_date"] is None
            missing = handle_message(db, "one", "Where is order ORD-0002?", conversation_id, graph=OfflineGraph())
            assert missing["fallback"]["orders"] == []
            listed = handle_message(db, "one", "List my orders", conversation_id, graph=OfflineGraph())
            assert [row["order_id"] for row in listed["fallback"]["orders"]] == ["ORD-0001"]
            assert listed["fallback"]["order_list"] is True

            faq = handle_message(db, "one", "What is the warranty policy?", conversation_id, graph=OfflineGraph())
            assert faq["sources"] == [{"id": "FAQ-1", "text": "Keep the receipt.", "similarity": 0.82}]
            prompt = handle_message(db, "one", "I need a human agent", conversation_id, graph=OfflineGraph())
            assert prompt["fallback"]["ticket_details"] is True
            draft = handle_message(db, "one", "I want to create a ticket", conversation_id, graph=OfflineGraph())
            assert draft["fallback"]["intent"] == "draft_ticket"
            combined = handle_message(db, "one", "Where is order ORD-0001? Please create a ticket for my order ORD-0001.",
                                      conversation_id, graph=OfflineGraph())
            assert combined["fallback"]["intents"] == ["orders", "draft_ticket"]
            assert combined["fallback"]["orders"][0]["order_id"] == "ORD-0001"
            assert combined["fallback"]["ticket_details"] is True
            saved_messages = [item for item in list_messages(db, conversation_id) if item.sender == "customer"]
            assert [item.intent for item in saved_messages] == [
                "greetings", "orders", "orders", "orders", "faq", "human_escalation", "draft_ticket", "draft_ticket",
            ]
            db.commit()

            ticket = create_ticket(CreateTicketRequest(
                conversation_id=conversation_id, category="Support or other issue",
                description="Please ask a human agent to review this",
            ), SimpleNamespace(user=db.get(User, "one")), db)
            assert ticket["description"] == "Please ask a human agent to review this"
            assert "Customer: Hello" in ticket["summary"]
            assert f"Assistant: {greeting['answer']}" in ticket["summary"]
            assert "Customer: I need a human agent" in ticket["summary"]
    finally:
        engine.dispose()


def test_real_graph_failure_uses_model_free_reply(tmp_path, monkeypatch):
    """A supervisor model error must reach the chat service fallback route."""
    monkeypatch.setattr(preprocess_module, "_nlp", lambda: None)

    class BrokenModel:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            raise genai.ModelUnavailable("offline")

    monkeypatch.setattr(supervisor, "get_llm", lambda: BrokenModel())
    engine = make_engine(tmp_path / "graph-fallback.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            db.add(User(id="one", name="one", email="one@example.com",
                        password_hash="x", role="customer", is_active=True))
            db.flush()
            chat_graph = graph.build_chat_graph(MemorySaver(), start_review=lambda ticket_id: None)
            response = handle_message(db, "one", "Hello", graph=chat_graph)
            assert response["answer"] in GREETING_RESPONSES
            assert response["fallback"]["mode"] == "fallback"
    finally:
        engine.dispose()


def test_no_faq_citation_gives_grounded_reply(monkeypatch):
    """Never invent an FAQ answer when TF-IDF finds no approved article."""
    monkeypatch.setattr(preprocess_module, "_nlp", lambda: None)
    monkeypatch.setattr(fallback_chat, "keyword_search", lambda query, top_k: [])
    result = fallback_chat.reply(None, "one", "What is the warranty policy?")
    assert result["sources"] == []
    assert "unable to process your request" in result["answer"]
    assert fallback_chat.classify_intent("How long does standard delivery take?") == "faq"


def test_offline_runs_each_matched_intent_once(monkeypatch):
    """Handle all matched intents in order without repeating an order lookup or ticket prompt."""
    monkeypatch.setattr(preprocess_module, "_nlp", lambda: None)
    looked_up = []
    details = {field: None for field in fallback_chat.ORDER_FIELDS}
    details["order_id"] = "ORD-0001"

    def lookup(db, customer_id, order_id):
        """Record each order lookup in this offline turn."""
        looked_up.append(order_id)
        return SimpleNamespace(**details)

    monkeypatch.setattr(fallback_chat, "get_customer_order", lookup)
    result = fallback_chat.reply(
        None, "one", "Hello, where is order ORD-0001? Please create a ticket about my order ORD-0001."
    )
    assert result["fallback"]["intents"] == ["greetings", "orders", "draft_ticket"]
    assert result["fallback"]["orders"] == [fallback_chat.order_details(SimpleNamespace(**details))]
    assert result["fallback"]["ticket_details"] is True
    assert looked_up == ["ORD-0001"]
    assert result["answer"].index("Here are your order details.") < result["answer"].index("I can create a support ticket.")
    assert result["answer"].count("I can create a support ticket.") == 1

    escalation = fallback_chat.reply(None, "one", "My damaged order ORD-0001 needs a human agent and a ticket.")
    assert {"orders", "draft_ticket", "human_escalation"}.issubset(escalation["fallback"]["intents"])
    assert escalation["answer"].count("I can create a support ticket.") == 1
    assert looked_up == ["ORD-0001", "ORD-0001"]

    bare_request = fallback_chat.reply(None, "one", "Order ticket")
    assert bare_request["fallback"]["intents"] == ["orders", "draft_ticket"]
    assert "Please provide your order ID" in bare_request["answer"]
    assert bare_request["fallback"]["ticket_details"] is True


def test_offline_intent_scores_use_frequency_and_importance(monkeypatch):
    """Importance wins equal counts, and enough repeated matches can change the winner."""
    monkeypatch.setattr(preprocess_module, "_nlp", lambda: None)
    assert fallback_chat.classify_intent("Order ticket") == "draft_ticket"

    fallback = fallback_chat.reply(None, "one", "Order order order ticket")["fallback"]
    assert fallback["intent_counts"] == {"orders": 3, "draft_ticket": 1}
    assert fallback["intent_scores"] == pytest.approx({"orders": 0.3, "draft_ticket": 0.225})
    assert fallback["intent"] == "orders"
    negated = fallback_chat.reply(None, "one", "not order order")["fallback"]
    assert negated["intent_counts"] == {"orders": 1}
    assert fallback_chat.classify_intent("damaged") == "complaint"


def test_data_vocabulary_and_five_random_greetings(monkeypatch):
    """Keep dictionary entries as sets and select from five local replies."""
    assert load_vocabulary() == INTENT_VOCABULARY
    assert len(GREETING_RESPONSES) == 5
    monkeypatch.setattr("shero_backend.fallbacks.greetings.random.choice", lambda options: options[-1])
    assert greeting_reply() == sorted(GREETING_RESPONSES)[-1]
    assert handle_turn(None, "one", "con-1", "Hello", [], {}, 0)["reply"] in GREETING_RESPONSES


def test_chat_ticket_uses_selected_order(monkeypatch):
    """A frontend order selection overrides the draft before ticket creation."""
    saved = []
    monkeypatch.setattr(nodes, "create_ticket", lambda draft, **kwargs: saved.append(draft))
    monkeypatch.setattr(nodes, "_start_review", lambda ticket_id: None)
    result = nodes.confirm_ticket({
        "messages": [{"role": "user", "content": "yes"}], "ticket_id": "ticket-1",
        "customer_id": "one", "conversation_id": "con-1",
        "pending_ticket": {"order_id": "ORD-OLD"}, "selected_order_id": "ORD-0001",
    })
    assert saved[0]["order_id"] == "ORD-0001"
    assert result["chat_closed"] is True


def test_chat_draft_marks_order_selection_for_frontend(tmp_path):
    """Persist the ticket confirmation marker in message history."""
    class DraftGraph:
        def stream(self, *args, **kwargs):
            yield {"draft_ticket": {"reply": "Reply yes to submit or no to cancel.",
                                    "pending_ticket": {"category": "Product issue", "order_id": "ORD-0001"}}}

    engine = make_engine(tmp_path / "draft-marker.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            db.add(User(id="one", name="one", email="one@example.com",
                        password_hash="x", role="customer", is_active=True))
            db.flush()
            response = handle_message(db, "one", "Create a ticket", graph=DraftGraph())
            saved = db.query(Message).filter_by(conversation_id=response["conversation_id"], sender="assistant").one()
            assert '"ticket_confirmation": true' in saved.thinking_json
            assert '"suggested_order_id": "ORD-0001"' in saved.thinking_json
    finally:
        engine.dispose()



def test_offline_list_request_returns_all_customer_orders(monkeypatch):
    monkeypatch.setattr(fallback_chat, "classify_intent", lambda _: "orders")
    monkeypatch.setattr(fallback_chat, "list_customer_orders", lambda db, customer: [
        SimpleNamespace(**{field: (f"ORD-{n}" if field == "order_id" else None)
                           for field in fallback_chat.ORDER_FIELDS}) for n in range(1, 4)
    ])
    result = fallback_chat.reply(None, "one", "show my first two orders")
    assert [order["order_id"] for order in result["fallback"]["orders"]] == ["ORD-1", "ORD-2", "ORD-3"]
    assert result["fallback"]["order_list"] is True
