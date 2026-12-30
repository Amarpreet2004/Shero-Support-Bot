"""Check retry timing, fallback selection and tool calls without API requests."""

import httpx
import pytest

from shero_backend.config import model_fallback as fallback


@pytest.mark.parametrize("error", [
    TimeoutError(), ConnectionError(), httpx.ReadTimeout("timeout"),
    type("RateLimit", (Exception,), {"code": 429})(),
    type("Unavailable", (Exception,), {"status_code": 503})(),
])
def test_temporary_error_retries_then_falls_back(monkeypatch, error):
    """Make two primary attempts with one delay, then use Groq."""
    calls, delays = [], []

    def invoke(provider, messages, **kwargs):
        calls.append(provider)
        if provider == "gemini":
            raise error
        return "fallback answer"

    monkeypatch.setattr(fallback.FallbackModel, "_invoke", lambda self, *args, **kwargs: invoke(*args, **kwargs))
    monkeypatch.setattr(fallback.time, "sleep", delays.append)
    assert fallback.FallbackModel().invoke([]) == "fallback answer"
    assert calls == ["gemini", "gemini", "groq"]
    assert delays == [0.25]


def test_permanent_error_switches_immediately(monkeypatch):
    """Avoid retrying invalid credentials or other permanent failures."""
    calls = []

    def invoke(self, provider, messages):
        calls.append(provider)
        if provider == "gemini":
            raise ValueError("Invalid credentials")
        return "groq"

    monkeypatch.setattr(fallback.FallbackModel, "_invoke", invoke)
    monkeypatch.setattr(fallback.time, "sleep", lambda _: pytest.fail("Unexpected retry"))
    assert fallback.FallbackModel().invoke([]) == "groq"
    assert calls == ["gemini", "groq"]


def test_success_after_retry_does_not_call_groq(monkeypatch):
    """Return the primary answer if the second attempt succeeds."""
    calls = []

    def invoke(self, provider, messages):
        calls.append(provider)
        if len(calls) == 1:
            raise TimeoutError()
        return "primary"

    monkeypatch.setattr(fallback.FallbackModel, "_invoke", invoke)
    monkeypatch.setattr(fallback.time, "sleep", lambda _: None)
    assert fallback.FallbackModel().invoke([]) == "primary"
    assert calls == ["gemini", "gemini"]


def test_tools_reach_fallback_and_its_errors_propagate(monkeypatch):
    """Bind the same tools to Groq and expose failure if it also fails."""
    bindings = []

    class Model:
        def bind_tools(self, tools, **kwargs):
            bindings.append((tools, kwargs))
            return self

        def invoke(self, messages):
            raise ValueError("Provider failed")

    monkeypatch.setattr(fallback, "create_model", lambda provider: Model())
    tools = [{"name": "list_orders"}]
    with pytest.raises(ValueError, match="Provider failed"):
        fallback.FallbackModel().bind_tools(tools, tool_choice="auto").invoke([])
    assert bindings == [
        (tools, {"tool_choice": "auto"}),
        (tools, {"tool_choice": "auto", "parallel_tool_calls": True}),
    ]


def test_fallback_preserves_multiple_tool_calls(monkeypatch):
    """Return every tool call from Groq after the primary provider fails."""
    from langchain_core.messages import AIMessage

    response = AIMessage(content="", tool_calls=[
        {"name": "search_faq", "args": {"query": "returns"}, "id": "faq"},
        {"name": "list_orders", "args": {}, "id": "orders"},
    ])

    class Model:
        def bind_tools(self, tools, **kwargs):
            assert kwargs["parallel_tool_calls"] is True
            return self

        def invoke(self, messages):
            return response

    def create(provider):
        if provider == "gemini":
            raise ValueError("Primary unavailable")
        return Model()

    monkeypatch.setattr(fallback, "create_model", create)
    result = fallback.FallbackModel().bind_tools([]).invoke([])
    assert result.tool_calls == response.tool_calls


def test_provider_timeout_and_retry_configuration(monkeypatch):
    """Set twelve-second requests and prevent hidden SDK retries."""
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("GROQ_MODEL", "test-model")
    monkeypatch.setattr(fallback, "ChatGoogleGenerativeAI", lambda **kwargs: kwargs)
    monkeypatch.setattr(fallback, "ChatGroq", lambda **kwargs: kwargs)
    assert fallback.create_model("gemini")["timeout"] == 12
    assert fallback.create_model("gemini")["max_retries"] == 1
    assert fallback.create_model("groq")["timeout"] == 12
    assert fallback.create_model("groq")["max_retries"] == 0
