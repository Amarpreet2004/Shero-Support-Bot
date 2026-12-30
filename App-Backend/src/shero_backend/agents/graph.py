"""Customer chat and asynchronous ticket review graphs."""

from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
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

class ChatState(TypedDict, total=False):
    customer_id: str
    conversation_id: str
    messages: list
    route: str
    tool_call: dict | None
    tool_result: dict | None
    reply: str
    pending_ticket: dict | None
    ticket_id: str | None
    chat_closed: bool
    failures: int


class ReviewState(TypedDict, total=False):
    ticket_id: str
    result: dict


def thread_config(thread_id):
    return {"configurable": {"thread_id": thread_id}}

def ticket_answer(message):
    answer = message.lower().strip(".! ")
    return answer if answer in CONFIRM | CANCEL else None

def review_node(state, session_factory=SessionLocal):
    ticket = get_ticket(state["ticket_id"], session_factory=session_factory)
    if ticket is None:
        raise ValueError("Ticket not found.")
    decision = interrupt({"ticket_id": state["ticket_id"], "status": ticket["status"]})
    return {
        "result": save_review(
            state["ticket_id"],
            decision,
            session_factory=session_factory,
        )
    }


def build_review_graph(checkpointer, session_factory=SessionLocal):
    def human_review(state):
        return review_node(state, session_factory=session_factory)

    graph = StateGraph(ReviewState)
    graph.add_node("human_review", human_review)
    graph.add_edge(START, "human_review")
    graph.add_edge("human_review", END)
    return graph.compile(checkpointer=checkpointer)

def input_route(state):
    if state.get("chat_closed"):
        return "closed"
    if state.get("pending_ticket"):
        return "confirm_ticket"
    return "supervisor"

def search_faq_node(state):
    return {"tool_result": search_faq(state["tool_call"]["arguments"].get("query", ""))}

_chat_session_factory = SessionLocal
_allowed_orders = None
_start_review = None


def lookup_order_node(state):
    
    order_id = state["tool_call"]["arguments"].get("order_id", "").strip().upper()
    if _allowed_orders is not None and order_id and order_id not in _allowed_orders:
        return {
            "tool_result": {"found": False, "message": "I couldn't find that order."}
        }
    return {
        "tool_result": lookup_order(
            order_id,
            customer_id=state.get("customer_id"),
            session_factory=_chat_session_factory,
        )
    }


def list_orders_node(state):
    result = list_orders(
        customer_id=state.get("customer_id"),
        session_factory=_chat_session_factory,
    )
    if result["found"] and _allowed_orders is not None:
        result["orders"] = [order for order in result["orders"] if order["order_id"] in _allowed_orders]
    return {"tool_result": result}


def format_result(state):

    result = state["tool_result"]
    
    if not result["found"]:
        failures = state.get("failures", 0) + 1
        if state.get("route") == "search_faq":
            reply = format_with_llm(
                FAQ_MISS_PROMPT,
                state.get("messages", []),
                fallback=FAQ_MISS_FALLBACK,
            )
            return {"reply": reply, "failures": failures}

        reply = result["message"]

        if failures >= 2 and "human support" not in reply:
            reply = f"{reply} Would you like human support?"
        
        return {"reply": reply, "failures": failures}

    if state["route"] == "list_orders":
        orders = result["orders"]
        if not orders:
            return {"reply": "You have no orders.", "failures": 0}
        labels = {
            "order_id": "Order number",
            "product_name": "Product name",
            "order_status": "Status",
            "order_date": "Ordered date",
        }
        reply = "\n\n".join(
            "\n".join(f"{label}: {order[key] if order[key] is not None else 'unavailable'}"
                    for key, label in labels.items())
            for order in orders
        )
        return {"reply": reply, "failures": 0}

    if state["route"] == "search_faq":
        
        matches = result.get("matches") or [result]
        context = "\n\n".join(
            f"{m['answer']}\nSource: {m['article_id']} - {m['title']} "
            f"({m['source']}, similarity {m['similarity']:.3f})"
            for m in matches
        )
        reply = format_with_llm(context, state.get("messages", []))
        return {"reply": reply, "failures": 0}

    date = result["estimated_delivery_date"] or "unavailable"
    
    context = f"{result['order_id']}: {result['status']}. Estimated delivery: {date}."
    reply = format_with_llm(context, state.get("messages", []))
    return {"reply": reply, "failures": 0}


def draft_ticket(state):
    try:
        draft = prepare_ticket(state["tool_call"]["arguments"])
    except (TypeError, ValueError) as exc:
        return {"reply": str(exc)}
    if _allowed_orders is not None and draft["order_id"] and draft["order_id"] not in _allowed_orders:
        return {
            "reply": "Please check the order ID or ask to submit the ticket without it."
        }

    return {
        "pending_ticket": draft,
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
        return {"pending_ticket": None, "ticket_id": None, "reply": "Ticket cancelled."}

    if answer not in CONFIRM:
        return {"reply": "Reply yes to submit the ticket or no to cancel."}

    ticket_id = state["ticket_id"]
    create_ticket(
        state["pending_ticket"],
        customer_id=state["customer_id"],
        conversation_id=state["conversation_id"],
        ticket_id=ticket_id,
        session_factory=_chat_session_factory,
    )
    _start_review(ticket_id)
    return {
        "pending_ticket": None,
        "chat_closed": True,
        "reply": f"Ticket {ticket_id} was forwarded for human review. This chat has ended.",
    }


def closed_node(_state):
    return {"reply": "This chat has ended."}


def finish(state):
    reply = {"role": "assistant", "content": state["reply"]}
    return {"messages": [*state["messages"], reply]}


def build_chat_graph(checkpointer, start_review, allowed_orders=None, session_factory=SessionLocal):
    global _chat_session_factory, _allowed_orders, _start_review
    _chat_session_factory = session_factory
    _allowed_orders = allowed_orders
    _start_review = start_review

    graph = StateGraph(ChatState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("search_faq", search_faq_node)
    graph.add_node("lookup_order", lookup_order_node)
    graph.add_node("list_orders", list_orders_node)
    graph.add_node("format_result", format_result)
    graph.add_node("draft_ticket", draft_ticket)
    graph.add_node("confirm_ticket", confirm_ticket)
    graph.add_node("closed", closed_node)
    graph.add_node("finish", finish)    
    graph.add_conditional_edges(
        START,
        input_route,
        {
            "supervisor": "supervisor",
            "confirm_ticket": "confirm_ticket",
            "closed": "closed",
        },
    )
    graph.add_conditional_edges(
        "supervisor",
        lambda state: state["route"],
        {
            "reply": "finish",
            "search_faq": "search_faq",
            "lookup_order": "lookup_order",
            "list_orders": "list_orders",
            "create_ticket": "draft_ticket",
        },
    )
    for node in ("search_faq", "lookup_order", "list_orders"):
        graph.add_edge(node, "format_result")
    for node in ("format_result", "draft_ticket", "confirm_ticket"):
        graph.add_edge(node, "finish")

    graph.add_edge("closed", END)
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=checkpointer)
