"""Intent classification and conversation aggregation behavior."""

from types import SimpleNamespace

import pytest
from shero_backend.services import intents


def messages(*labels):
    return [SimpleNamespace(sender="customer", intent=label) for label in labels]


@pytest.mark.parametrize(("labels", "expected"), [
    ([], None),
    ([None, "unknown", "create_ticket"], None),
    (["greeting", "greeting"], "greeting"),
    (["greeting", "faq"], "faq"),
    (["faq", "order_status", "faq"], "faq"),
    (["faq", "order_status"], "order_status"),
    (["faq", "complaint", "faq"], "complaint"),
    (["complaint", "human_handoff"], "human_handoff"),
    (["greetings", "greetings"], "greetings"),
    (["greetings", "orders", "faq"], "faq"),
    (["faq", "draft_ticket"], "draft_ticket"),
    (["draft_ticket", "human_escalation"], "human_escalation"),
])
def test_conversation_intent(labels, expected):
    records = messages(*labels)
    records.append(SimpleNamespace(sender="assistant", intent="human_handoff"))
    assert intents.conversation_intent(records) == expected


def test_validate_intent():
    assert intents.valid_intent("faq") == "faq"
    assert intents.valid_intent("invented") == "unknown"
    assert intents.valid_intent(None) == "unknown"
