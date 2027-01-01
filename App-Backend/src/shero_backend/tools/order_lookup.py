"""Read an order from the existing order service."""

from shero_backend.repositories.database import SessionLocal
from shero_backend.services.order_service import get_customer_order, list_customer_orders, select_order_range


ORDER_FIELDS = (
    "order_id", "order_date", "product_name",
    "quantity", "unit_price", "order_total", "order_status", "dispatched_date",
    "estimated_delivery_date", "delivered_date", "last_event",
)


def order_details(order) -> dict:
    """Serialize all order fields with lossless, JSON-safe prices."""
    details = {field: getattr(order, field) for field in ORDER_FIELDS}
    for field in ("unit_price", "order_total"):
        if details[field] is not None:
            details[field] = str(details[field])
    return details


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
        details = order_details(order)
        return {"found": True, **details, "status": order.order_status, "product": order.product_name}



def list_orders(
    *,
    customer_id: str | None = None,
    session_factory=SessionLocal,
    limit: int | None = None,
    oldest: bool = False,
    start: int | None = None,
    end: int | None = None,
) -> dict:
    """Return full order details for the authenticated customer."""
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
        return {"found": True, "orders": [order_details(order) for order in orders]}
