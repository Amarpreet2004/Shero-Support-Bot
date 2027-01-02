"""Small, deterministic intent classifier requiring no language model."""

import re

from shero_backend.fallbacks.vocabulary import COMPLAINTS, GREETINGS

ORDER_ID = re.compile(r"\bORD-?\d+\b", re.IGNORECASE)
HUMAN = re.compile(r"\b(?:human|agent|representative|person|reviewer|ticket|support team)\b", re.IGNORECASE)
LIST = re.compile(r"\b(?:all|my|list|show|view|previous|past|recent|history)\b.*\b(?:orders|purchases)\b|\border history\b", re.IGNORECASE)
ORDER = re.compile(r"\b(?:my|this|specific|track|status of|where is|where's)\b.*\b(?:order|parcel|package|shipment)\b|\b(?:track|tracking)\b", re.IGNORECASE)
POLICY = re.compile(r"\b(?:policy|policies|how (?:do|can|long)|what (?:is|are)|when|eligible|eligibility|fee|cost|window)\b", re.IGNORECASE)


def classify(message: str) -> str:
    """Choose one intent; explicit human requests precede reported problems."""
    text = message.strip().lower()
    tokens = set(re.findall(r"[a-z]+", text))
    if HUMAN.search(text):
        return "human_handoff"
    if tokens & COMPLAINTS and not POLICY.search(text):
        return "complaint"
    if ORDER_ID.search(text) or LIST.search(text) or ORDER.search(text):
        return "order_status"
    if tokens and tokens <= (GREETINGS | {"good", "you", "thank", "very", "much"}):
        return "greeting"
    return "faq" if tokens else "unknown"
