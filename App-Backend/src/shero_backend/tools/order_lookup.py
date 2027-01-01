"""Read an order from the existing order service."""

from shero_backend.repositories.database import SessionLocal
from shero_backend.services.order_service import get_customer_order, list_customer_orders, select_order_range


def lookup_order(
    order_id: str,
    *,
    customer_id: str | None = None,
    session_factory=SessionLocal,
) -> dict:
    order_id = order_id.strip().upper()
    if not order_id:
        return {"found": False, "message": "What's your order ID?"}

    if not customer_id or not customer_id.strip():
        return {"found": False, "message": "Please sign in to check your order."}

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
            "last_event": order.last_event,
        }


def list_orders(
    *,
    customer_id: str | None = None,
    session_factory=SessionLocal,
    limit: int | None = None,
    oldest: bool = False,
    start: int | None = None,
    end: int | None = None,
) -> dict:
    """Return order summaries for the authenticated customer."""
    if not customer_id or not customer_id.strip():
        return {"found": False, "message": "Please sign in to check your orders."}

    with session_factory() as session:
        if start is not None or end is not None:
            try:
                orders = select_order_range(session, customer_id, start, end)
            except ValueError as exc:
                return {"found": False, "message": str(exc)}
        else:
            orders = list_customer_orders(session, customer_id)
        if start is None and end is None and isinstance(limit, int) and not isinstance(limit, bool) and limit > 0:
            orders = sorted(
                orders,
                key=lambda order: (order.order_date or "", order.order_id),
                reverse=not oldest,
            )[:limit]
        return {
            "found": True,
            "orders": [
                {
                    "order_id": order.order_id,
                    "product_name": order.product_name,
                    "order_status": order.order_status,
                    "order_date": order.order_date,
                }
                for order in orders
            ],
        }
