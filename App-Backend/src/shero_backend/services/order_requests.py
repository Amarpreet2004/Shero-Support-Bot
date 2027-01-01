"""Recognize explicit requests for an order list or a specific order."""
import re

ORDER_ID = re.compile(r"\bORD[- ]?(\d+)\b", re.IGNORECASE)
_LIST_ACTION = r"(?:list|show|display|view|see|give|find)"
_ORDER_PLURAL = r"(?:orders|purchases)"
_ORDINALS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
    "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
    "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20,
}
_ORDINAL = r"(?:\d{1,4}(?:st|nd|rd|th)|" + "|".join(_ORDINALS) + r")"
_POSITION = re.compile(
    rf"\b(?:(?P<rank>{_ORDINAL})[\s-]+)?"
    r"(?P<direction>latest|newest|oldest|earliest|most[\s-]+recent)"
    r"[\s-]+(?:order|purchase)\b", re.IGNORECASE,
)


def positional_order_request(message: str) -> tuple[str, int] | None:
    """Return an explicit oldest/newest position, never infer an unspecified one."""
    if ORDER_ID.search(message) or requests_order_list(message):
        return None
    # Mutations and handoffs need their normal workflows, not a read-only shortcut.
    if re.search(r"\b(?:cancel|return|refund|replace|exchange|change|modify|ticket|human|agent|representative|support|damaged|broken|defective|complaint|problem|issue|not|don't|dont|never)\b", message, re.IGNORECASE):
        return None
    matches = list(_POSITION.finditer(message))
    if len(matches) != 1:
        return None
    match = matches[0]
    raw_rank = (match.group("rank") or "first").lower()
    rank = _ORDINALS.get(raw_rank) if raw_rank in _ORDINALS else int(re.match(r"\d+", raw_rank).group())
    if rank < 1:
        return None
    direction = "oldest" if match.group("direction").lower() in {"oldest", "earliest"} else "latest"
    return direction, rank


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
    if ORDER_ID.search(message) or requests_order_list(message) or positional_order_request(message):
        return False
    if re.search(r"\b(?:ticket|human|agent|representative|person|support)\b", text):
        return False
    return bool(re.search(r"\b(?:my|our|the|this)\s+(?:latest\s+|recent\s+|current\s+)?(?:order|purchase|package|parcel|shipment)\b", text)
                and re.search(r"\b(?:where|status|track|tracking|check|find|show|locate|arrive|delivery|deliver|shipped|shipping|dispatched|cancel|delayed|late|missing|lost)\b", text))
