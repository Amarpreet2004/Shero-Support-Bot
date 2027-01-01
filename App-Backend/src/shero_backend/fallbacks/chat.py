"""Model-free customer support replies used when Gemini is unavailable."""

import re
from functools import lru_cache

from shero_backend.config.settings import TOP_K
from shero_backend.fallbacks.dictionary import INTENT_VOCABULARY
from shero_backend.fallbacks.lookup import dictionary_lookup
from shero_backend.fallbacks.preprocess import preprocess
from shero_backend.rag.retrieval.keyword_retriever import keyword_search
from shero_backend.repositories import conversations
from shero_backend.services.order_service import get_customer_order, list_customer_orders

ORDER_ID = re.compile(r"\bORD[- ]?(\d+)\b", re.IGNORECASE)
ORDER_FIELDS = (
    "order_id", "order_date", "product_name", "quantity", "unit_price",
    "order_total", "order_status", "dispatched_date",
    "estimated_delivery_date", "delivered_date",
)


def requests_order_list(message: str) -> bool:
    """Recognize explicit list requests when the model is unavailable."""
    text = message.lower()
    if re.search(r"\b(?:do not|don't|dont|never)\s+(?:show|list|display)\b", text):
        return False
    return bool(re.search(r"\b(?:list|show|display|view|see|give|find)\b.{0,45}\b(?:orders|purchases)\b", text)
                or re.search(r"\b(?:order|purchase)\s+(?:history|list)\b", text)
                or re.search(r"\b(?:all|past|previous)\s+(?:my\s+)?(?:orders|purchases)\b", text))


@lru_cache(maxsize=1)
def _intent_words() -> dict[str, dict[str, str]]:
    """Normalize dictionary words the same way as each customer message."""
    return {name: {token: name for word in words for token in preprocess(word)}
            for name, words in INTENT_VOCABULARY.items()}


def classify_intent(message: str) -> str:
    """Preprocess the message, then match the five intent dictionaries."""
    tokens = preprocess(message)
    matches = {
        name: dictionary_lookup(tokens, words)
        for name, words in _intent_words().items()
    }
    human_hits = set(matches["human_escalation"])
    repeated_words = {"again", "repeated", "repeatedly"}
    if human_hits - repeated_words or (human_hits and matches["complaints"]):
        return "human_escalation"
    ticket_hits = set(matches["draft_ticket"])
    ticket_request = (ticket_hits & {"ticket", "case", "complaint", "reviewer", "lodge"} or
                      ticket_hits & {"create", "open", "raise", "submit", "file"} and
                      ticket_hits & {"request", "report", "support"})
    if ticket_request or matches["complaints"]:
        return "draft_ticket"
    order_request = (matches["orders"] and
                     (re.search(r"\b(my|mine|our)\b", message, re.IGNORECASE) or
                      set(tokens) & {"list", "show", "check", "track", "lookup", "find",
                                     "current", "latest", "recent", "history", "where"}))
    if ORDER_ID.search(message) or order_request:
        return "orders"
    if matches["greetings"]:
        return "greetings"
    return "faq"


def order_details(order) -> dict:
    """Expose only the requested order fields to the signed-in customer."""
    details = {}
    for field in ORDER_FIELDS:
        value = getattr(order, field)
        details[field] = str(value) if value is not None else None
    return details


def conversation_history(db, customer_id: str, conversation_id: str) -> str:
    """Attach every saved conversation turn to a fallback ticket."""
    if conversations.get_conversation(db, conversation_id, customer_id) is None:
        raise LookupError("Conversation not found")
    messages = conversations.list_messages(db, conversation_id)
    if not messages:
        raise ValueError("Cannot create a ticket for an empty conversation")
    return "\n".join(f"{item.sender.capitalize()}: {item.content}" for item in messages)


def reply(db, customer_id: str, message: str) -> dict:
    """Answer from dictionaries, owned orders, or TF-IDF without calling an LLM."""
    intent = classify_intent(message)
    if intent not in {"human_escalation", "draft_ticket"} and requests_order_list(message):
        intent = "orders"
    result = {"answer": "", "sources": [], "fallback": {"mode": "fallback", "intent": intent}}
    if intent == "greetings":
        result["answer"] = "Hello, how can I help you?"
    elif intent in {"human_escalation", "draft_ticket"}:
        result["answer"] = "I can create a support ticket. Please choose a category and enter a short description below."
        result["fallback"]["ticket_details"] = True
    elif intent == "orders":
        match = ORDER_ID.search(message)
        if match:
            order = get_customer_order(db, customer_id, f"ORD-{match.group(1)}")
            orders = [order_details(order)] if order else []
            result["answer"] = "Here are your order details." if order else "I couldn't find that order on your account."
        elif requests_order_list(message):
            orders = [order_details(order) for order in list_customer_orders(db, customer_id)]
            result["answer"] = "Here are your orders." if orders else "I couldn't find any orders on your account."
        else:
            result["answer"] = "Please provide your order ID so I can check it."
            return result
        result["fallback"]["orders"] = orders
        result["fallback"]["order_list"] = match is None
    else:
        try:
            matches = keyword_search(message, top_k=TOP_K)
        except Exception:
            matches = []
        result["sources"] = [
            {"id": str(item["article_id"]), "text": str(item.get("chunk") or item["answer"]),
             "similarity": item["similarity"]}
            for item in matches
        ]
        result["answer"] = ("\n\n".join(f"{item.get('chunk') or item['answer']} [Source: {item['article_id']}]" for item in matches)
                            if matches else "I'm unable to process your request at this time. Please try again or ask for human support.")
    return result
