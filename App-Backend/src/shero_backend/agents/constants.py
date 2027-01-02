"""Static constants used by the chat graph nodes."""

from shero_backend.agents.prompts import FAQ_MISS_FALLBACK, OUT_OF_SCOPE_REPLY

CONFIRM = {"yes", "confirm"}
CANCEL = {"no", "cancel"}

ORDER_LABELS = {
    "order_id": "Order number",
    "order_date": "Ordered date",
    "product_name": "Product name",
    "quantity": "Quantity",
    "unit_price": "Unit price",
    "order_total": "Order total",
    "order_status": "Status",
    "dispatched_date": "Dispatched date",
    "estimated_delivery_date": "Estimated delivery",
    "delivered_date": "Delivered date",
    "last_event": "Last event",
}

DATE_FIELDS = {
    "order_date",
    "dispatched_date",
    "estimated_delivery_date",
    "delivered_date",
}

HANDOFF_REPLY = (
    "I can help prepare a request for human review. "
    "Please describe the issue and your preferred contact channel: chat, email, or phone."
)

INTENT_REPLIES = {
    "greeting": ("Hello! How can I help you today?", "answered"),
    "unsupported": (OUT_OF_SCOPE_REPLY, "answered"),
    "faq": (FAQ_MISS_FALLBACK, "fallback"),
    "order_status": ("Please provide your order ID so I can check it.", "pending"),
    "complaint": (HANDOFF_REPLY, "pending"),
    "human_handoff": (HANDOFF_REPLY, "pending"),
}

DEFAULT_REPLY = "Could you clarify what you need? You can also ask for human support."
