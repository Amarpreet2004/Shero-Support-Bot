from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from shero_backend.models.order import Order
from shero_backend.models.user import User
from shero_backend.tools.order_lookup import lookup_order


def test_lookup_requires_customer_and_only_returns_owned_orders():
    engine = create_engine("sqlite:///:memory:")
    User.__table__.create(engine)
    Order.__table__.create(engine)
    sessions = sessionmaker(bind=engine)
    with sessions.begin() as db:
        db.add_all([
            User(id="customer-1", name="One", email="one@example.com", password_hash="x", role="customer", is_active=True),
            User(id="customer-2", name="Two", email="two@example.com", password_hash="x", role="customer", is_active=True),
        ])
        db.flush()
        db.add(Order(order_id="ORD-1", customer_id="customer-1", order_date="2026-01-01",
                     product_sku="SKU", product_name="Mug", quantity=1,
                     unit_price=Decimal("10"), order_total=Decimal("10"),
                     order_status="shipped", estimated_delivery_date="2026-01-05"))

    assert not lookup_order(" ", session_factory=sessions)["found"]
    assert not lookup_order("ORD-1", session_factory=sessions)["found"]
    assert not lookup_order("ORD-1", customer_id="customer-2", session_factory=sessions)["found"]
    result = lookup_order(" ord-1 ", customer_id="customer-1", session_factory=sessions)
    assert result == {
        "found": True, "order_id": "ORD-1",
        "order_date": "2026-01-01", "product_name": "Mug",
        "quantity": 1, "unit_price": "10", "order_total": "10", "order_status": "shipped",
        "dispatched_date": None, "estimated_delivery_date": "2026-01-05",
        "delivered_date": None, "last_event": None, "status": "shipped", "product": "Mug",
    }
    with pytest.raises(PermissionError):
        lookup_order("ORD-1", customer_id="unknown", session_factory=sessions)
    engine.dispose()
