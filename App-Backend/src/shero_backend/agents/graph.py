"""Connect the customer chat and human review graph nodes."""

from functools import partial

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from shero_backend.agents import nodes
from shero_backend.agents.nodes import (
    closed_node, confirm_ticket, draft_ticket, finish, format_result,
    list_orders_node, lookup_order_node, review_node, search_faq_node,
    supervisor_node,
)
from shero_backend.agents.state import ChatState, ReviewState
from shero_backend.repositories.database import SessionLocal


def thread_config(thread_id):
    """Provide a stable checkpoint ID for a conversation or ticket."""
    return {"configurable": {"thread_id": thread_id}}


def build_review_graph(checkpointer, session_factory=SessionLocal):
    """Connect the human review node to a checkpointer."""
    graph = StateGraph(ReviewState)
    graph.add_node("human_review", partial(review_node, session_factory=session_factory))
    graph.add_edge(START, "human_review")
    graph.add_edge("human_review", END)
    return graph.compile(checkpointer=checkpointer)


def input_route(state):
    """Choose the first chat node from the current graph state."""
    if state.get("chat_closed"):
        return "closed"
    if state.get("pending_ticket"):
        return "confirm_ticket"
    return "supervisor"


def supervisor_route(state):
    """Give each read-only tool its own input in the same graph step."""
    if state["route"] == "tools":
        return [
            Send(call["name"], {"customer_id": state.get("customer_id"), "tool_call": call})
            for call in state["tool_calls"]
        ]
    return state["route"]


def build_chat_graph(checkpointer, start_review, allowed_orders=None, session_factory=SessionLocal):
    """Connect chat nodes and configure their shared dependencies."""
    nodes._chat_session_factory = session_factory
    nodes._allowed_orders = allowed_orders
    nodes._start_review = start_review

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
        {"supervisor": "supervisor", "confirm_ticket": "confirm_ticket", "closed": "closed"},
    )
    graph.add_conditional_edges(
        "supervisor",
        supervisor_route,
        {
            "reply": "format_result", "search_faq": "search_faq",
            "lookup_order": "lookup_order", "list_orders": "list_orders",
            "create_ticket": "draft_ticket",
        },
    )
    for node in ("search_faq", "lookup_order", "list_orders"):
        graph.add_edge(node, "supervisor")
    graph.add_edge("format_result", END)
    for node in ("draft_ticket", "confirm_ticket"):
        graph.add_edge(node, "finish")
    graph.add_edge("closed", END)
    graph.add_edge("finish", END)
    return graph.compile(checkpointer=checkpointer).with_config({"recursion_limit": 5})
