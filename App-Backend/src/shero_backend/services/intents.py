"""Message intent labels and on-demand conversation aggregation."""

from collections import Counter
from typing import Literal, get_args

Intent = Literal["faq", "order_status", "complaint", "human_handoff", "greeting", "unsupported", "unknown"]
INTENTS = frozenset(get_args(Intent))


def valid_intent(value) -> str:
    """Accept only known labels from the supervisor or graph nodes."""
    return value if isinstance(value, str) and value in INTENTS else "unknown"


def conversation_intent(messages) -> str | None:
    """Calculate the primary intent from ordered customer messages.

    Handoff takes precedence over complaint. Otherwise use the most frequent
    substantive label, breaking ties by recency; greetings are used only alone.
    Unknown and legacy labels are excluded from the calculation.
    """
    labels = [message.intent for message in messages
              if message.sender == "customer" and message.intent in INTENTS
              and message.intent != "unknown"]
    for priority in ("human_handoff", "complaint"):
        if priority in labels:
            return priority
    substantive = [label for label in labels if label != "greeting"]
    if not substantive:
        return "greeting" if labels else None
    counts = Counter(substantive)
    highest = max(counts.values())
    return next(label for label in reversed(substantive) if counts[label] == highest)
