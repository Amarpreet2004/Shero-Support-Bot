"""Read an order from the existing order service."""

from sqlalchemy.orm import Session

from shero_backend.repositories.database import SessionLocal
from shero_backend.services.order_service import get_customer_order
from shero_backend.services.orders import get_order


def lookup_order(
    order_id: str,
    *,
    customer_id: str | None = None,
    db: Session | None = None,
    session_factory=SessionLocal,
) -> dict:
    order_id = order_id.strip().upper()
    if not order_id:
        return {"found": False, "message": "What's your order ID?"}

    if customer_id is not None:
        if db is not None:
            order = get_customer_order(db, customer_id, order_id)
        else:
            with session_factory() as session:
                order = get_customer_order(session, customer_id, order_id)
        if order is None:
            return {"found": False, "message": "I couldn't find that order. Please check the ID."}
        return {
            "found": True,
            "order_id": order.order_id,
            "status": order.order_status,
            "product": order.product_name,
            "estimated_delivery_date": order.estimated_delivery_date,
        }

    row = get_order(order_id)
    if row is None:
        return {"found": False, "message": "I couldn't find that order. Please check the ID."}

    return {
        "found": True,
        "order_id": row["order_id"],
        "status": row["order_status"],
        "product": row["product_name"],
        "estimated_delivery_date": row["estimated_delivery_date"],
    }
