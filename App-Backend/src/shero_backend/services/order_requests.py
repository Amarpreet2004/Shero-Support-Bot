"""Recognize explicit requests for an order list or a specific order."""
import re

ORDER_ID = re.compile(r"\bORD[- ]?(\d+)\b", re.IGNORECASE)
_LIST_ACTION = r"(?:list|show|display|view|see|give|find)"
_ORDER_PLURAL = r"(?:orders|purchases)"


def requests_order_list(message: str) -> bool:
    """List orders only when the customer explicitly asks for a collection."""
    text = message.lower()
    if re.search(r"\b(?:do not|don't|dont|never)\s+(?:show|list|display)\b", text):
        return False
    return bool(re.search(rf"\b{_LIST_ACTION}\b.{{0,45}}\b{_ORDER_PLURAL}\b", text)
                or re.search(r"\b(?:order|purchase)\s+(?:history|list)\b", text)
                or re.search(r"\b(?:all|past|previous)\s+(?:my\s+)?(?:orders|purchases)\b", text))


def asks_for_unidentified_order(message: str) -> bool:
    """Recognize a specific customer order request that needs an ID."""
    text = message.lower()
    if ORDER_ID.search(message) or requests_order_list(message):
        return False
    if re.search(r"\b(?:ticket|human|agent|representative|person|support)\b", text):
        return False
    return bool(re.search(r"\b(?:my|our|the|this)\s+(?:latest\s+|recent\s+|current\s+)?(?:order|purchase|package|parcel|shipment)\b", text)
                and re.search(r"\b(?:where|status|track|tracking|check|find|show|locate|arrive|delivery|deliver|shipped|shipping|dispatched|cancel|delayed|late|missing|lost)\b", text))
