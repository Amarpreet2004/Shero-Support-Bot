"""LLM routing for the support graph."""
import json

from shero_backend.agents.llm import extract_text, get_llm
from shero_backend.agents.prompts import SYSTEM
from shero_backend.config.genai import ModelUnavailable
from shero_backend.agents.tool_definitions import TOOLS
from shero_backend.services.intents import valid_intent


TOOL_NAMES = {item.name for item in TOOLS}

def supervisor_node(state):
    """Choose the next batch of tools or finish with the collected results."""
    direct = {
        "route": "reply",
        "tool_call": None,
        "reply": "Could you clarify what you need?",
        "intent": "unknown",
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
            [{"role": "system", "content": SYSTEM}, *context, *state["messages"][-6:]]
        )
    except ModelUnavailable:
        raise
    except Exception:
        if state.get("tool_results"):
            return {"route": "reply"}
        return {
            **direct,
            "llm_unavailable": True,
            "reply": "I'm having trouble right now. Please try again or ask for human support.",
        }

    calls = [] if results else (ai_msg.tool_calls or [])

    if not calls:
        if results:
            return {"route": "reply"}
        text = extract_text(ai_msg)
        try:
            parsed = json.loads(text)
        except (TypeError, ValueError):
            parsed = None
        if isinstance(parsed, dict) and isinstance(parsed.get("reply"), str):
            return {**direct, "intent": valid_intent(parsed.get("intent")),
                    "reply": parsed["reply"].strip() or direct["reply"]}
        return {**direct, "reply": text or direct["reply"]}

    attempts = dict(state.get("tool_attempts", {}))
    batch = []
    ticket = None
    call_intents = []
    for call in calls:
        name, arguments = call.get("name"), call.get("args")
        if (
            not isinstance(name, str) or name not in TOOL_NAMES
            or not isinstance(arguments, dict)
            or any(not isinstance(value, str) for value in arguments.values())
        ):
            continue
        call_intents.append(valid_intent(arguments.get("intent")))
        item = {"name": name, "arguments": {key: value for key, value in arguments.items() if key != "intent"}}
        if name == "create_ticket":
            ticket = ticket or item
        elif attempts.get(name, 0) < 3 and item not in batch:
            batch.append(item)
            attempts[name] = attempts.get(name, 0) + 1

    intent = call_intents[0] if call_intents and len(set(call_intents)) == 1 else "unknown"
    if batch:
        return {"route": "tools", "tool_calls": batch, "tool_attempts": attempts, "reply": "", "intent": intent}
    if ticket:
        return {"route": "create_ticket", "tool_call": ticket, "reply": "", "intent": intent}
    return {"route": "reply"} if results else direct
