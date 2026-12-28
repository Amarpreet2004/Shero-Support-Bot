"""Customer chat and asynchronous ticket review graphs."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from shero_backend.agents.llm import format_with_llm
from shero_backend.agents.prompts import FAQ_MISS_FALLBACK, FAQ_MISS_PROMPT
from shero_backend.agents.supervisor import supervisor_node
from shero_backend.config.ids import new_ticket_id
from shero_backend.repositories.database import SessionLocal
from shero_backend.tools.create_ticket import create_ticket, prepare_ticket
from shero_backend.tools.order_lookup import lookup_order
from shero_backend.tools.search_faq import search_faq
from shero_backend.tools.ticket_review import save_review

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


def build_review_graph(checkpointer, session_factory=SessionLocal):
    def review(state):
        decision = interrupt({"ticket_id": state["ticket_id"], "status": "queued"})
        return {
            "result": save_review(
                state["ticket_id"],
                decision,
                session_factory=session_factory,
            )
        }

    graph = StateGraph(ReviewState)
    graph.add_node("human_review", review)
    graph.add_edge(START, "human_review")
    graph.add_edge("human_review", END)
    return graph.compile(checkpointer=checkpointer)


def input_route(state):
    if state.get("chat_closed"):
        return "closed"
    if state.get("pending_ticket"):
        return "ticket"
    return "supervisor"


def search_faq_node(state):
    return {"tool_result": search_faq(state["tool_call"]["arguments"].get("query", ""))}


def lookup_order_node(state, allowed_orders=None, session_factory=SessionLocal):
    order_id = state["tool_call"]["arguments"].get("order_id", "").strip().upper()
    if allowed_orders is not None and order_id and order_id not in allowed_orders:
        return {
            "tool_result": {"found": False, "message": "I couldn't find that order."}
        }
    return {
        "tool_result": lookup_order(
            order_id,
            customer_id=state.get("customer_id"),
            session_factory=session_factory,
        )
    }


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


def draft_ticket(state, allowed_orders=None):
    try:
        draft = prepare_ticket(state["tool_call"]["arguments"])
    except (TypeError, ValueError) as exc:
        return {"reply": str(exc)}
    if allowed_orders is not None and draft["order_id"] and draft["order_id"] not in allowed_orders:
        return {
            "reply": "Please check the order ID or ask to submit the ticket without it."
        }
    return {
        "pending_ticket": draft,
        "ticket_id": new_ticket_id(),
        "reply": (
            f"{draft['category']}: {draft['description']}. "
            f"Preferred channel: {draft['contact_channel']}. "
            "Reply yes to submit or no to cancel."
        ),
    }


def confirm_ticket(state, start_review, session_factory=SessionLocal):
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
        session_factory=session_factory,
    )
    start_review(ticket_id)
    return {
        "pending_ticket": None,
        "chat_closed": True,
        "reply": f"Ticket {ticket_id} was forwarded for human review. This chat has ended.",
    }


def finish(state):
    reply = {"role": "assistant", "content": state["reply"]}
    return {"messages": [*state["messages"], reply]}


def build_chat_graph(checkpointer, start_review, allowed_orders=None, session_factory=SessionLocal):
    def draft(state):
        return draft_ticket(state, allowed_orders)

    def confirm(state):
        return confirm_ticket(state, start_review, session_factory=session_factory)

    def lookup(state):
        return lookup_order_node(state, allowed_orders, session_factory=session_factory)

    ticket = StateGraph(ChatState)

    ticket.add_node("draft_ticket", draft)
    ticket.add_node("confirm_ticket", confirm)
    ticket.add_conditional_edges(
        START,
        lambda state: (
            "confirm_ticket" if state.get("pending_ticket") else "draft_ticket"
        ),
        {"confirm_ticket": "confirm_ticket", "draft_ticket": "draft_ticket"},
    )
    ticket.add_edge("draft_ticket", END)
    ticket.add_edge("confirm_ticket", END)

    graph = StateGraph(ChatState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("search_faq", search_faq_node)
    graph.add_node("lookup_order", lookup)
    graph.add_node("format_result", format_result)
    graph.add_node("ticket", ticket.compile())
    graph.add_node("closed", lambda state: {"reply": "This chat has ended."})
    graph.add_node("finish", finish)
    graph.add_conditional_edges(
        START,
        input_route,
        {
            "supervisor": "supervisor",
            "ticket": "ticket",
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
            "create_ticket": "ticket",
        },
    )
    for node in ("search_faq", "lookup_order"):
        graph.add_edge(node, "format_result")
    for node in ("format_result", "ticket"):
        graph.add_edge(node, "finish")
    graph.add_edge("closed", END)
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=checkpointer)
