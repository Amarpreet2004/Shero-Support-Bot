"""LLM routing for the support graph."""
import json
from typing import get_args

from shero_backend.agents.llm import extract_text, get_llm
from shero_backend.agents.prompts import SYSTEM
from shero_backend.config.genai import ModelUnavailable
from shero_backend.models.ticket import TicketCategory


def tool_schema(name, description, required, optional=()):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {
                    field: {"type": "string"} for field in [*required, *optional]
                },
                "required": required,
                "additionalProperties": False,
            },
        },
    }


TOOLS = [
    tool_schema("search_faq", "Search approved store FAQs.", ["query"]),
    tool_schema("lookup_order", "Check a specific order by its ID.", ["order_id"]),
    tool_schema("list_orders", "List order numbers, product names, statuses and ordered dates for the signed-in customer.", []),
    tool_schema(
        "create_ticket",
        "Prepare a ticket draft when the customer wants human support.",
        ["category", "summary", "contact_channel"],
        ("order_id",),
    ),
]
TOOLS[-1]["function"]["parameters"]["properties"]["category"]["enum"] = list(get_args(TicketCategory))
TOOL_NAMES = {tool["function"]["name"] for tool in TOOLS}

def supervisor_node(state):
    """Choose the next batch of tools or finish with the collected results."""
    direct = {
        "route": "reply",
        "tool_call": None,
        "reply": "Could you clarify what you need?",
    }

    try:
        results = state.get("tool_results", [])
        context = []
        if results:
            context = [{"role": "user", "content": (
                "Tool results so far: " + json.dumps(results, default=str) +
                " Finish using these results. If information is missing, ask for clarification."
            )}]
        model = get_llm()
        if not results:
            model = model.bind_tools(TOOLS)
        ai_msg = model.invoke(
            [{"role": "system", "content": SYSTEM}, *context, *state["messages"][-1:]]
        )
    except ModelUnavailable:
        raise
    except Exception:
        if state.get("tool_results"):
            return {"route": "reply"}
        return {
            **direct,
            "reply": "I'm having trouble right now. Please try again or ask for human support.",
        }

    calls = [] if results else (ai_msg.tool_calls or [])

    if not calls:
        if results:
            return {"route": "reply"}
        return {**direct, "reply": extract_text(ai_msg) or direct["reply"]}

    attempts = dict(state.get("tool_attempts", {}))
    batch = []
    ticket = None
    for call in calls:
        name, arguments = call.get("name"), call.get("args")
        if (
            not isinstance(name, str) or name not in TOOL_NAMES
            or not isinstance(arguments, dict)
            or any(not isinstance(value, str) for value in arguments.values())
        ):
            continue
        item = {"name": name, "arguments": arguments}
        if name == "create_ticket":
            ticket = ticket or item
        elif attempts.get(name, 0) < 3 and item not in batch:
            batch.append(item)
            attempts[name] = attempts.get(name, 0) + 1

    if batch:
        return {"route": "tools", "tool_calls": batch, "tool_attempts": attempts, "reply": ""}
    if ticket:
        return {"route": "create_ticket", "tool_call": ticket, "reply": ""}
    return {"route": "reply"} if results else direct
