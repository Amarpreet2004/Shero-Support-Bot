"""State definitions for the customer chat and ticket review graphs."""

from typing import Annotated, TypedDict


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
    pending_ticket: dict | None
    ticket_id: str | None
    chat_closed: bool
    failures: int


class ReviewState(TypedDict, total=False):
    ticket_id: str
    result: dict
