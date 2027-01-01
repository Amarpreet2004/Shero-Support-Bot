"""State definitions for the customer chat and ticket review graphs."""

from typing import Annotated, TypedDict
from shero_backend.models.ticket import TicketCategory


def merge_tool_results(previous, new):
    """Collect branch results, or reset them at the start of a message."""
    return [] if new is None else previous + new


class ChatState(TypedDict, total=False):
    customer_id: str
    conversation_id: str
    messages: list
    route: str
    tool_call: dict | None
    tool_calls: list
    tool_results: Annotated[list, merge_tool_results]
    tool_attempts: dict
    reply: str
    intent: str
    pending_ticket: dict | None
    selected_order_id: str | None
    category: TicketCategory | None
    summary: str | None
    description: str | None
    ticket_id: str | None
    chat_closed: bool
    failures: int
    outcome: str
    llm_unavailable: bool


class ReviewState(TypedDict, total=False):
    ticket_id: str
    result: dict
