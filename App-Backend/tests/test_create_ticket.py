from decimal import Decimal

import pytest
from sqlalchemy.orm import sessionmaker

from shero_backend.models.base import Base
from shero_backend.models.conversation import Conversation, Message
from shero_backend.models.order import Order
from shero_backend.models.ticket import Ticket
from shero_backend.models.user import User
from shero_backend.repositories.database import make_engine
from shero_backend.tools.create_ticket import create_ticket


@pytest.fixture
def sessions(tmp_path):
    engine = make_engine(tmp_path / "tickets.db")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    with factory.begin() as db:
        db.add_all([User(id=uid, name=uid, email=f"{uid}@example.com", password_hash="x", role="customer", is_active=True)
                    for uid in ("one", "two")])
        db.flush()
        db.add_all([Conversation(id="con-one", customer_id="one", title="One"),
                    Conversation(id="con-two", customer_id="two", title="Two")])
        db.add(Order(order_id="ORD-1", customer_id="one", order_date="2026-01-01", product_sku="SKU",
                     product_name="Mug", quantity=1, unit_price=Decimal("10"), order_total=Decimal("10"),
                     order_status="shipped"))
        db.flush()
        db.add(Message(id="msg-one", conversation_id="con-one", sender="customer", content="Help me"))
    yield factory
    engine.dispose()


DRAFT = {"category": "delivery", "description": "Package delayed", "contact_channel": "email", "order_id": "ord-1"}


def test_create_ticket_uses_customer_scoped_repository(sessions):
    args = {"customer_id": "one", "conversation_id": "con-one", "ticket_id": "ticket-1", "session_factory": sessions}
    result = create_ticket(DRAFT, **args)
    assert result == {"ticket_id": "ticket-1", "status": "queued"}
    assert create_ticket(DRAFT, **args) == result
    with sessions() as db:
        summary = db.get(Ticket, "ticket-1").summary
        assert all(value in summary for value in ("Help me", "delivery", "Package delayed", "email"))
    with pytest.raises(LookupError):
        create_ticket(DRAFT, customer_id="two", conversation_id="con-one", session_factory=sessions)
    with pytest.raises(LookupError):
        create_ticket(DRAFT, customer_id="two", conversation_id="con-two", session_factory=sessions)
    with pytest.raises(ValueError):
        create_ticket({**DRAFT, "order_id": ""}, customer_id="two", conversation_id="con-two", ticket_id="ticket-1", session_factory=sessions)


def test_supplied_session_is_not_committed(sessions):
    with sessions() as db:
        result = create_ticket({**DRAFT, "order_id": ""}, customer_id="two", conversation_id="con-two", db=db)
        assert db.get(Ticket, result["ticket_id"]) is not None
        db.rollback()
    with sessions() as db:
        assert db.get(Ticket, result["ticket_id"]) is None
