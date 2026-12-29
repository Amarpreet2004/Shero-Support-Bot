"""Order operations scoped to an active customer."""
from sqlalchemy.orm import Session

from shero_backend.repositories import orders
from shero_backend.services.conversation_service import _validate_customer


def get_customer_order(db: Session, customer_id: str, order_id: str):
    _validate_customer(db, customer_id)
    return orders.get_customer_order(db, order_id.strip().upper(), customer_id)


def list_customer_orders(db: Session, customer_id: str):
    _validate_customer(db, customer_id)
    return orders.list_customer_orders(db, customer_id)
