"""Nodes for the SHERO chat and human review graphs."""

from datetime import date
from uuid import uuid4

from langgraph.types import interrupt

from shero_backend.agents.prompts import FAQ_MISS_FALLBACK, OUT_OF_SCOPE_REPLY
from shero_backend.agents.supervisor import supervisor_node  # Re-exported for graph.py.
from shero_backend.repositories.database import SessionLocal
from shero_backend.tools.create_ticket import create_ticket, prepare_ticket
from shero_backend.tools.order_lookup import list_orders, lookup_order
from shero_backend.tools.search_faq import search_faq
from shero_backend.tools.ticket_review import get_ticket, save_review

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
HANDOFF_REPLY = (
    "I can help prepare a request for human review. "
    "Please describe the issue and your preferred contact channel: chat, email, or phone."
)
INTENT_REPLIES = {
    "greeting": ("Hello! How can I help you today?", "answered"),
    "unsupported": (OUT_OF_SCOPE_REPLY, "answered"),
    "order_status": ("Please provide your order ID so I can check it.", "pending"),
    "complaint": (HANDOFF_REPLY, "pending"),
    "human_handoff": (HANDOFF_REPLY, "pending"),
}
DEFAULT_REPLY = "Could you clarify what you need? You can also ask for human support."

_chat_session_factory = SessionLocal
_allowed_orders = None
_start_review = None


def _order_allowed(order_id):
    return _allowed_orders is None or not order_id or order_id in _allowed_orders

 
def save_tool_result(state, result):
    name = (state.get("tool_call") or {}).get("name")
    return {"tool_results": [{"name": name, "result": result}]}


def search_faq_node(state):
    query = state["tool_call"]["arguments"].get("query", "")
    return save_tool_result(state, search_faq(query))


def lookup_order_node(state):
    order_id = state["tool_call"]["arguments"].get("order_id", "").strip().upper()

    if not _order_allowed(order_id):
        return save_tool_result(state, {"found": False, "message": "I couldn't find that order."})
    result = lookup_order(
        order_id, customer_id=state.get("customer_id"), session_factory=_chat_session_factory,
    )
    return save_tool_result(state, result)


def list_orders_node(state):
    args = (state.get("tool_call") or {}).get("arguments", {})

    oldest = args.get("oldest", False)
    if isinstance(oldest, str):
        oldest = oldest.strip().lower() == "true"
    result = list_orders(
        customer_id=state.get("customer_id"),
        session_factory=_chat_session_factory,
        limit=args.get("limit"),
        oldest=oldest is True,
        **{key: args[key] for key in ("start", "end") if key in args},
    )
    
    if result["found"] and _allowed_orders is not None:
        result["orders"] = [
            order for order in result["orders"] if order["order_id"] in _allowed_orders
        ]
    return save_tool_result(state, result)


def _display_order_value(key, value):
    if value is None:
        return "unavailable"
    if key in {"order_date", "dispatched_date", "estimated_delivery_date", "delivered_date"}:
        try:
            return date.fromisoformat(str(value)).strftime("%d-%m-%Y")
        except ValueError:
            pass
    return value


def _format_one_result(item):
    """Convert one tool result to text, without updating state."""
    name, result = item["name"], item["result"]
    if not result["found"]:
        return FAQ_MISS_FALLBACK if name == "search_faq" else result["message"]

    if name == "list_orders":
        blocks = []
        for order in result["orders"]:
            lines = []
            for key, label in ORDER_LABELS.items():
                if key in order:
                    value = _display_order_value(key, order[key])
                    lines.append(f"{label}: {value}")
            blocks.append("  \n".join(lines))
        return "\n\n".join(blocks) or "You have no orders."

    if name == "search_faq":
        matches = result.get("matches") or [result]
        return "\n\n".join(
            f"{match['answer']}\nSource: {match['article_id']} - {match['title']} "
            f"({match['source']}, similarity {match['similarity']:.3f})"
            for match in matches
        )

    if "product_name" in result and "order_status" in result:
        return "  \n".join(
            f"{label}: {_display_order_value(key, result[key])}"
            for key, label in ORDER_LABELS.items() if key in result
        )
    status = result.get("status") or "unavailable"
    delivery_date = _display_order_value("estimated_delivery_date", result.get("estimated_delivery_date"))
    event = result.get("last_event") or "unavailable"
    return f"{result['order_id']}: {status}. Estimated delivery: {delivery_date}. Last event: {event}."


def _format_result(state):
    results = state.get("tool_results", [])
    previous_failures = state.get("failures", 0)
    if not results:
        intent = state.get("intent")
        if intent == "faq":
            return {
                "reply": FAQ_MISS_FALLBACK,
                "failures": previous_failures + 1,
                "outcome": "fallback",
            }
        reply, outcome = INTENT_REPLIES.get(intent, (DEFAULT_REPLY, "pending"))
        return {"reply": reply, "outcome": outcome}

    failed = any(not item["result"]["found"] for item in results)
    failures = previous_failures + 1 if failed else 0
    has_faq_hit = any(
        item["name"] == "search_faq" and item["result"]["found"] for item in results
    )
    if state.get("reply") and has_faq_hit:
        reply = state["reply"]
    else:
        reply = "\n\n".join(_format_one_result(item) for item in results)
        single_faq = len(results) == 1 and results[0]["name"] == "search_faq"
        if failures >= 2 and not single_faq and "human support" not in reply.lower():
            reply += " Would you like human support?"

    return {"reply": reply, "failures": failures, "outcome": "fallback" if failed else "answered"}


def finish(state):
    message = {"role": "assistant", "content": state["reply"]}
    return {"messages": [*state.get("messages", []), message]}


def format_result(state):
    update = _format_result(state)
    update.update(finish({**state, **update}))
    return update


def ticket_answer(message):
    answer = message.lower().strip(".! ")
    return answer if answer in CONFIRM | CANCEL else None


def draft_ticket(state):
    try:
        draft = prepare_ticket(state["tool_call"]["arguments"])
    except (TypeError, ValueError) as exc:
        return {"reply": str(exc)}

    if not _order_allowed(draft["order_id"]):
        return {"reply": "Please check the order ID or ask to submit the ticket without it."}
    return {
        "pending_ticket": draft,
        "category": draft["category"],
        "summary": draft["summary"],
        "description": draft["description"],
        "ticket_id": f"tkt_{uuid4().hex}",
        "reply": (
            f"{draft['category']}: {draft['description']}. "
            f"Preferred channel: {draft['contact_channel']}. "
            "Reply yes to submit or no to cancel."
        ),
    }


def confirm_ticket(state):
    answer = ticket_answer(state["messages"][-1]["content"])
    if answer in CANCEL:
        return {
            "pending_ticket": None, "ticket_id": None, "category": None,
            "summary": None, "description": None,
            "reply": "Ticket cancelled.", "intent": "human_handoff",
        }
    if answer not in CONFIRM:
        return {
            "pending_ticket": state["pending_ticket"],
            "reply": "Reply yes to submit the ticket or no to cancel.", "intent": "unknown",
        }

    ticket_id = state["ticket_id"]
    draft = dict(state["pending_ticket"])
    if state.get("selected_order_id") is not None:
        draft["order_id"] = state["selected_order_id"]
    create_ticket(
        draft, customer_id=state["customer_id"],
        conversation_id=state["conversation_id"], ticket_id=ticket_id,
        session_factory=_chat_session_factory,
    )
    _start_review(ticket_id)
    return {
        "pending_ticket": None, "chat_closed": True, "intent": "human_handoff",
        "reply": f"Ticket {ticket_id} was forwarded for human review. This chat has ended.",
    }


def review_node(state, session_factory=SessionLocal):
    ticket_id = state["ticket_id"]
    ticket = get_ticket(ticket_id, session_factory=session_factory)
    if ticket is None:
        raise ValueError("Ticket not found.")
    decision = interrupt({"ticket_id": ticket_id, "status": ticket["status"]})
    return {"result": save_review(ticket_id, decision, session_factory=session_factory)}


def closed_node(_state):
    return {"reply": "This chat has ended.", "intent": "unknown"}
