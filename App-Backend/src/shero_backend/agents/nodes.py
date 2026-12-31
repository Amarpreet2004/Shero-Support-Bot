"""Node implementations for the chat and review graphs."""

import json
from uuid import uuid4

from langgraph.types import interrupt

from shero_backend.agents.llm import format_with_llm
from shero_backend.agents.prompts import FAQ_MISS_FALLBACK, FAQ_MISS_PROMPT
from shero_backend.agents.supervisor import supervisor_node
from shero_backend.repositories.database import SessionLocal
from shero_backend.tools.create_ticket import create_ticket, prepare_ticket
from shero_backend.tools.order_lookup import list_orders, lookup_order
from shero_backend.tools.search_faq import search_faq
from shero_backend.tools.ticket_review import get_ticket, save_review

CONFIRM = {"yes", "confirm"}
CANCEL = {"no", "cancel"}

_chat_session_factory = SessionLocal
_allowed_orders = None
_start_review = None


def ticket_answer(message):
    """Recognize a ticket confirmation or cancellation."""
    answer = message.lower().strip(".! ")
    return answer if answer in CONFIRM | CANCEL else None


def review_node(state, session_factory=SessionLocal):
    """Pause for a human decision and save the review result."""
    ticket = get_ticket(state["ticket_id"], session_factory=session_factory)
    if ticket is None:
        raise ValueError("Ticket not found.")
    decision = interrupt({"ticket_id": state["ticket_id"], "status": ticket["status"]})
    return {"result": save_review(state["ticket_id"], decision, session_factory=session_factory)}


def search_faq_node(state):
    """Search the FAQ for the supervisor's query."""
    return save_tool_result(state, search_faq(state["tool_call"]["arguments"].get("query", "")))


def lookup_order_node(state):
    """Look up a customer order within the configured order set."""
    order_id = state["tool_call"]["arguments"].get("order_id", "").strip().upper()
    if _allowed_orders is not None and order_id and order_id not in _allowed_orders:
        return save_tool_result(state, {"found": False, "message": "I couldn't find that order."})
    return save_tool_result(state, lookup_order(
        order_id, customer_id=state.get("customer_id"), session_factory=_chat_session_factory,
    ))


def list_orders_node(state):
    """List the customer's orders within the configured order set."""
    result = list_orders(customer_id=state.get("customer_id"), session_factory=_chat_session_factory)
    if result["found"] and _allowed_orders is not None:
        result["orders"] = [order for order in result["orders"] if order["order_id"] in _allowed_orders]
    return save_tool_result(state, result)


def save_tool_result(state, result):
    """Return this branch's result for the graph to merge."""
    item = {"name": (state.get("tool_call") or {}).get("name"), "result": result}
    return {"tool_results": [item]}


def format_result(state):
    """Format and append the reply in one step within the recursion budget."""
    result = _format_result(state)
    return {**result, **finish({**state, **result})}


def _format_result(state):
    """Turn a tool result into a customer-facing reply."""
    results = state.get("tool_results", [])
    if len(results) > 1:
        context = json.dumps(results, default=str)
        fallback = (FAQ_MISS_FALLBACK if not any(item["result"].get("found") for item in results)
                    else "I couldn't complete the answer. Would you like human support?")
        return {"reply": format_with_llm(context, state.get("messages", []), fallback=fallback), "failures": 0}
    if not results:
        return {"reply": state.get("reply") or "Could you clarify what you need?"}
    result = results[0]["result"]
    route = results[0]["name"]
    if not result["found"]:
        failures = state.get("failures", 0) + 1
        if route == "search_faq":
            reply = format_with_llm(FAQ_MISS_PROMPT, state.get("messages", []), fallback=FAQ_MISS_FALLBACK)
            return {"reply": reply, "failures": failures}
        reply = result["message"]
        if failures >= 2 and "human support" not in reply:
            reply = f"{reply} Would you like human support?"
        return {"reply": reply, "failures": failures}

    if route == "list_orders":
        orders = result["orders"]
        if not orders:
            return {"reply": "You have no orders.", "failures": 0}
        labels = {
            "order_id": "Order number", "product_name": "Product name",
            "order_status": "Status", "order_date": "Ordered date",
        }
        reply = "\n\n".join(
            "\n".join(f"{label}: {order[key] if order[key] is not None else 'unavailable'}"
                      for key, label in labels.items())
            for order in orders
        )
        return {"reply": reply, "failures": 0}

    if route == "search_faq":
        matches = result.get("matches") or [result]
        context = "\n\n".join(
            f"{match['answer']}\nSource: {match['article_id']} - {match['title']} "
            f"({match['source']}, similarity {match['similarity']:.3f})"
            for match in matches
        )
        return {"reply": format_with_llm(context, state.get("messages", [])), "failures": 0}

    date = result["estimated_delivery_date"] or "unavailable"
    context = f"{result['order_id']}: {result['status']}. Estimated delivery: {date}."
    return {"reply": format_with_llm(context, state.get("messages", [])), "failures": 0}


def draft_ticket(state):
    """Prepare a ticket draft and ask the customer to confirm it."""
    try:
        draft = prepare_ticket(state["tool_call"]["arguments"])
    except (TypeError, ValueError) as exc:
        return {"reply": str(exc)}
    if _allowed_orders is not None and draft["order_id"] and draft["order_id"] not in _allowed_orders:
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
    """Create or cancel the pending ticket based on the customer's reply."""
    answer = ticket_answer(state["messages"][-1]["content"])
    if answer in CANCEL:
        return {"pending_ticket": None, "ticket_id": None, "category": None,
                "summary": None, "description": None, "reply": "Ticket cancelled."}
    if answer not in CONFIRM:
        return {"pending_ticket": state["pending_ticket"],
                "reply": "Reply yes to submit the ticket or no to cancel."}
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
        "pending_ticket": None,
        "chat_closed": True,
        "reply": f"Ticket {ticket_id} was forwarded for human review. This chat has ended.",
    }


def closed_node(_state):
    """Tell the customer that the chat has ended."""
    return {"reply": "This chat has ended."}


def finish(state):
    """Append the assistant reply to graph message history."""
    reply = {"role": "assistant", "content": state["reply"]}
    return {"messages": [*state.get("messages", []), reply]}
