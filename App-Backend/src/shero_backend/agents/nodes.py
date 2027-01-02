"""Nodes for the SHERO chat and human review graphs."""

from uuid import uuid4

from langgraph.types import interrupt

from shero_backend.agents.constants import CANCEL, CONFIRM, DEFAULT_REPLY, INTENT_REPLIES
from shero_backend.agents.helper_nodes import _format_one_result, ticket_answer
from shero_backend.agents.supervisor import supervisor_node
from shero_backend.repositories.database import SessionLocal
from shero_backend.tools.create_ticket import create_ticket, prepare_ticket
from shero_backend.tools.order_lookup import list_orders, lookup_order
from shero_backend.tools.search_faq import search_faq
from shero_backend.tools.ticket_review import get_ticket, save_review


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
        return save_tool_result(
            state,
            {"found": False, "message": "I couldn't find that order."},
        )

    result = lookup_order(
        order_id,
        customer_id=state.get("customer_id"),
        session_factory=_chat_session_factory,
    )

    return save_tool_result(state, result)


def list_orders_node(state):
    args = (state.get("tool_call") or {}).get("arguments", {})

    oldest = args.get("oldest", False)

    if isinstance(oldest, str):
        oldest = oldest.strip().lower() == "true"

    date_filters = {
        key: args[key]
        for key in ("start", "end")
        if key in args
    }

    result = list_orders(
        customer_id=state.get("customer_id"),
        session_factory=_chat_session_factory,
        limit=args.get("limit"),
        oldest=oldest is True,
        **date_filters,
    )

    if result["found"] and _allowed_orders is not None:
        result["orders"] = [
            order for order in result["orders"]
            if order["order_id"] in _allowed_orders
        ]

    return save_tool_result(state, result)


def finish(state):
    message = {"role": "assistant", "content": state["reply"]}
    return {"messages": [*state.get("messages", []), message]}


def format_result(state):
    results = state.get("tool_results", [])
    previous_failures = state.get("failures", 0)

    if not results:
        reply, outcome = INTENT_REPLIES.get(
            state.get("intent"),
            (DEFAULT_REPLY, "pending"),
        )
        update = {
            "reply": reply,
            "outcome": outcome,
            "failures": previous_failures + int(outcome == "fallback"),
        }
    else:
        failed = any(not item["result"]["found"] for item in results)
        failures = previous_failures + 1 if failed else 0
        has_faq_hit = any(
            item["name"] == "search_faq" and item["result"]["found"]
            for item in results
        )
        if state.get("reply") and has_faq_hit:
            reply = state["reply"]
        else:
            reply = "\n\n".join(_format_one_result(item) for item in results)
            single_faq = len(results) == 1 and results[0]["name"] == "search_faq"
            if failures >= 2 and not single_faq and "human support" not in reply.lower():
                reply += " Would you like human support?"
        update = {
            "reply": reply,
            "failures": failures,
            "outcome": "fallback" if failed else "answered",
        }

    return {**update, **finish({**state, **update})}


def draft_ticket(state):
    try:
        draft = prepare_ticket(state["tool_call"]["arguments"])
    except (TypeError, ValueError) as exc:
        return {"reply": str(exc)}

    if not _order_allowed(draft["order_id"]):
        return {
            "reply": "Please check the order ID or ask to submit the ticket without it."
        }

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
            "pending_ticket": None,
            "ticket_id": None,
            "category": None,
            "summary": None,
            "description": None,
            "reply": "Ticket cancelled.",
            "intent": "human_handoff",
        }

    if answer not in CONFIRM:
        return {
            "pending_ticket": state["pending_ticket"],
            "reply": "Reply yes to submit the ticket or no to cancel.",
            "intent": "unknown",
        }

    ticket_id = state["ticket_id"]
    draft = dict(state["pending_ticket"])

    if state.get("selected_order_id") is not None:
        draft["order_id"] = state["selected_order_id"]

    create_ticket(
        draft,
        customer_id=state["customer_id"],
        conversation_id=state["conversation_id"],
        ticket_id=ticket_id,
        session_factory=_chat_session_factory,
    )

    _start_review(ticket_id)

    return {
        "pending_ticket": None,
        "chat_closed": True,
        "intent": "human_handoff",
        "reply": f"Ticket {ticket_id} was forwarded for human review. This chat has ended.",
    }


def review_node(state, session_factory=SessionLocal):
    ticket_id = state["ticket_id"]
    ticket = get_ticket(ticket_id, session_factory=session_factory)

    if ticket is None:
        raise ValueError("Ticket not found.")

    decision = interrupt({
        "ticket_id": ticket_id,
        "status": ticket["status"],
    })

    return {
        "result": save_review(
            ticket_id,
            decision,
            session_factory=session_factory,
        )
    }


def closed_node(_state):
    return {"reply": "This chat has ended.", "intent": "unknown"}