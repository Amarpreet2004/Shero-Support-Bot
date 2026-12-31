from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from shero_backend.models.conversation import Message
from shero_backend.models.order import Order
from shero_backend.models.user import User
from shero_backend.repositories.database import init_db, make_engine
from shero_backend.services.chat_service import handle_message
from shero_backend.services.order_requests import positional_order_request


@pytest.mark.parametrize(("text", "expected"), [
    ("my latest order", ("latest", 1)),
    ("status of my most recent order", ("latest", 1)),
    ("give me my 5th latest order", ("latest", 5)),
    ("my fifth-latest order", ("latest", 5)),
    ("my oldest order", ("oldest", 1)),
    ("my second oldest order", ("oldest", 2)),
    ("What is the order status?", None),
    ("list my orders", None),
    ("cancel my latest order", None),
    ("my latest order is damaged", None),
    ("show my latest order ORD-0001", None),
])
def test_positional_recognition(text, expected):
    assert positional_order_request(text) == expected


def test_customer_position_queries_and_missing_orders(tmp_path):
    class UnexpectedGraph:
        def stream(self, *args, **kwargs):
            pytest.fail("positional order lookup should not call the model")
    engine = make_engine(tmp_path / "ranked-orders.db")
    init_db(engine)
    try:
        with Session(engine) as db:
            for user in ("one", "two", "empty"):
                db.add(User(id=user, name=user, email=f"{user}@example.com", password_hash="x", role="customer", is_active=True))
            db.flush()
            # Two orders share a date; order ID is the deterministic tie-breaker.
            for number, date, owner in [(1, "2026-01-01", "one"), (2, "2026-01-02", "one"),
                                        (3, "2026-01-03", "one"), (4, "2026-01-04", "one"),
                                        (5, "2026-01-05", "one"), (6, "2026-01-05", "one"),
                                        (99, "2026-12-31", "two")]:
                db.add(Order(order_id=f"ORD-{number:04d}", customer_id=owner, order_date=date,
                             product_sku="SKU", product_name=f"Item {number}", quantity=1,
                             unit_price=Decimal("10"), order_total=Decimal("10"), order_status="shipped"))
            db.flush()
            latest = handle_message(db, "one", "Give me my latest order", graph=UnexpectedGraph())
            assert "ORD-0006" in latest["answer"] and "ORD-0099" not in latest["answer"]
            assert "Item 6" in latest["answer"] and "shipped" in latest["answer"]
            fifth = handle_message(db, "one", "Show my 5th latest order", graph=UnexpectedGraph())
            assert "ORD-0002" in fifth["answer"]
            oldest = handle_message(db, "one", "What is my oldest order?", graph=UnexpectedGraph())
            assert "ORD-0001" in oldest["answer"]
            second_oldest = handle_message(db, "one", "Show my second oldest order", graph=UnexpectedGraph())
            assert "ORD-0002" in second_oldest["answer"]
            missing = handle_message(db, "one", "Show my 10th latest order", graph=UnexpectedGraph())
            assert "couldn't find" in missing["answer"].lower() and "ORD-" not in missing["answer"]
            empty = handle_message(db, "empty", "Show my latest order", graph=UnexpectedGraph())
            assert "couldn't find" in empty["answer"].lower()
            customer = db.query(Message).filter_by(conversation_id=latest["conversation_id"], sender="customer").one()
            assert customer.intent == "order_status"
    finally:
        engine.dispose()
