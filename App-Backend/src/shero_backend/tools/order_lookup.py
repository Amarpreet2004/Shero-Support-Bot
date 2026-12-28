"""Read a synthetic order from the existing order service."""

from shero_backend.services.orders import get_order


def lookup_order(order_id):
    order_id = order_id.strip().upper()
    if not order_id:
        return {"found": False, "message": "What's your order ID?"}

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
