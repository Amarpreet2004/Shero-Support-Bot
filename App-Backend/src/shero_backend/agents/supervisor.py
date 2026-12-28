"""LLM routing for the support graph."""
from langchain_google_genai import ChatGoogleGenerativeAI

from shero_backend.agents.llm import extract_text
from shero_backend.config.settings import GOOGLE_API_KEY, SUPPORT_LLM_MODEL
from shero_backend.agents.prompts import SYSTEM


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
    tool_schema(
        "create_ticket",
        "Prepare a ticket draft when the customer wants human support.",
        ["category", "description", "contact_channel"],
        ("order_id",),
    ),
]
TOOL_NAMES = {tool["function"]["name"] for tool in TOOLS}

def supervisor_node(state):
    """Choose one route and return a partial graph state update."""
    direct = {
        "route": "reply",
        "tool_call": None,
        "tool_result": None,
        "reply": "Could you clarify what you need?",
    }

    try:
        ai_msg = ChatGoogleGenerativeAI(model=SUPPORT_LLM_MODEL, google_api_key=GOOGLE_API_KEY).bind_tools(TOOLS).invoke(
            [{"role": "system", "content": SYSTEM}, *state["messages"]]
        )
    except Exception:
        return {
            **direct,
            "reply": "I'm having trouble right now. Please try again or ask for human support.",
        }

    calls = ai_msg.tool_calls or []

    if not calls:
        return {**direct, "reply": extract_text(ai_msg) or direct["reply"]}
    if len(calls) != 1:
        return {**direct, "reply": "Could you ask about one issue at a time?"}

    name = calls[0].get("name")
    arguments = calls[0].get("args")
    if (
        not isinstance(name, str)
        or name not in TOOL_NAMES
        or not isinstance(arguments, dict)
        or any(not isinstance(value, str) for value in arguments.values())
    ):
        return direct

    return {
        "route": name,
        "tool_call": {"name": name, "arguments": arguments},
        "tool_result": None,
        "reply": "",
    }
