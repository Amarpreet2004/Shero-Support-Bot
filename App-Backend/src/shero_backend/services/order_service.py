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


def select_order_range(db: Session, customer_id: str, start: int | None, end: int | None):
    """Select inclusive positions from the customer's orders, newest or oldest first."""
    if (start is None) != (end is None):
        raise ValueError("Please specify both the start and end of the order range.")
    
    if start is not None and (type(start) is not int or type(end) is not int or
                              start == 0 or end == 0 or start * end < 0 or abs(start) > abs(end)):
        raise ValueError("Please provide a valid order range in the same direction.")
    
    customer_orders = list_customer_orders(db, customer_id)
    if start is None:
        return customer_orders
    
    ordered = sorted(customer_orders, key=lambda order: (order.order_date or "", order.order_id),
                    reverse=start > 0)
    
    selected = ordered[abs(start) - 1:abs(end)]
    if not selected:
        raise ValueError("I couldn't find an order in that position range.")
    return selected
