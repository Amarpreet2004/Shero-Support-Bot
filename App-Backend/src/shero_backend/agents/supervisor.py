"""LLM routing for the support graph."""
import json

from shero_backend.agents.llm import extract_text, get_llm
from shero_backend.agents.prompts import OUT_OF_SCOPE_REPLY, SYSTEM
from shero_backend.config.genai import ModelUnavailable
from shero_backend.agents.tool_definitions import TOOLS
from shero_backend.services.intents import valid_intent
from shero_backend.services.order_requests import ORDER_ID, requests_order_list


TOOL_NAMES = {item.name for item in TOOLS}


def _parse_response(text):
    """Parse a plain or fenced JSON object returned by the model."""
    text = text.strip()
    candidate = text
    lines = text.splitlines()
    if len(lines) >= 3 and lines[0].strip().lower() in {"```", "```json"} and lines[-1].strip() == "```":
        candidate = "\n".join(lines[1:-1]).strip()
    try:
        parsed = json.loads(candidate)
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _response_text(text):
    """Unwrap the model's structured reply, including a fenced JSON response."""
    text = text.strip()
    parsed = _parse_response(text)
    if isinstance(parsed, dict) and isinstance(parsed.get("reply"), str):
        return parsed["reply"].strip()
    return text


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
        if any(item.get("name") == "search_faq" and item.get("result", {}).get("found")
               for item in state.get("tool_results", [])):
            raise ModelUnavailable("Unable to generate a response from tool results") from None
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
            if not any(item.get("name") == "search_faq" and item.get("result", {}).get("found")
                       for item in results):
                return {"route": "reply"}
            answer = _response_text(extract_text(ai_msg))
            if not answer:
                raise ModelUnavailable("The model returned an empty response")
            return {"route": "reply", "reply": answer}
        text = extract_text(ai_msg)
        parsed = _parse_response(text)
        if isinstance(parsed, dict) and isinstance(parsed.get("reply"), str):
            intent = valid_intent(parsed.get("intent"))
            if intent == "unsupported":
                return {**direct, "intent": intent, "reply": OUT_OF_SCOPE_REPLY}
            return {**direct, "intent": intent,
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
        if valid_intent(arguments.get("intent")) == "unsupported":
            return {**direct, "intent": "unsupported", "reply": OUT_OF_SCOPE_REPLY}
        if name == "list_orders" and state.get("messages"):
            latest_customer = next((item.get("content", "") for item in reversed(state["messages"])
                                    if isinstance(item, dict) and item.get("role") in {"user", "customer"}), "")
            if not requests_order_list(latest_customer):
                return {**direct, "intent": "order_status", "reply": "Please provide your order ID so I can check it."}
        if name == "lookup_order" and state.get("messages"):
            supplied_ids = {
                match.group(1)
                for message in state["messages"]
                if isinstance(message, dict) and message.get("role") in {"user", "customer"}
                for match in ORDER_ID.finditer(message.get("content", ""))
            }
            requested_id = ORDER_ID.fullmatch(arguments.get("order_id", "").strip())
            if requested_id is None or requested_id.group(1) not in supplied_ids:
                return {**direct, "intent": "order_status", "reply": "Please provide your order ID so I can check it."}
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
