from types import SimpleNamespace

import pytest

from shero_backend.agents import llm
from shero_backend.services import conversation_summary as service


def test_llm_summary_uses_redacted_full_conversation(monkeypatch):
    messages = [SimpleNamespace(sender="customer", content="My email is person@example.com; order ORD-123 is delayed"),
                SimpleNamespace(sender="assistant", content="I can check that for you.")]
    monkeypatch.setattr(service, "get_conversation", lambda *args: object())
    monkeypatch.setattr(service, "list_messages", lambda *args: messages)
    captured = []

    class Model:
        def invoke(self, prompt):
            captured.extend(prompt)
            return SimpleNamespace(content="Order ORD-123 is delayed; the customer requested help.")

    monkeypatch.setattr(llm, "get_llm", Model)
    result = service.generate_conversation_summary(None, "conversation", "customer")
    assert result == "Order ORD-123 is delayed; the customer requested help."
    assert "person@example.com" not in captured[1]["content"]
    assert "Assistant: I can check that for you." in captured[1]["content"]


@pytest.mark.parametrize("response", [None, ""])
def test_summary_falls_back_when_model_unavailable_or_empty(monkeypatch, response):
    messages = [SimpleNamespace(sender="customer", content="Where is ORD-123?"),
                SimpleNamespace(sender="assistant", content="Please wait.")]
    monkeypatch.setattr(service, "get_conversation", lambda *args: object())
    monkeypatch.setattr(service, "list_messages", lambda *args: messages)

    class Model:
        def invoke(self, prompt):
            if response is None:
                raise RuntimeError("offline")
            return SimpleNamespace(content=response)

    monkeypatch.setattr(llm, "get_llm", Model)
    assert service.generate_conversation_summary(None, "conversation", "customer") == "Customer: Where is ORD-123?"


def test_summary_does_not_send_other_customers_conversations(monkeypatch):
    monkeypatch.setattr(service, "get_conversation", lambda *args: None)
    monkeypatch.setattr(llm, "get_llm", lambda: pytest.fail("model must not be called"))
    with pytest.raises(ValueError, match="Conversation not found"):
        service.generate_conversation_summary(None, "conversation", "other")
