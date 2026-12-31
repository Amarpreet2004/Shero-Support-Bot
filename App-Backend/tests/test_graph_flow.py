"""Exercise supervisor routing through the real LangGraph connections."""

from threading import Barrier
from types import SimpleNamespace

from langgraph.checkpoint.memory import MemorySaver

from shero_backend.agents import graph, nodes, supervisor


def test_supervisor_uses_multiple_tools_then_formats(monkeypatch):
    """Return tool results to the supervisor until it can finish a reply."""
    calls = iter(["search_faq", None])
    prompts = []

    class FakeLLM:
        def bind_tools(self, _tools):
            return self

        def invoke(self, messages):
            prompts.append(messages)
            name = next(calls)
            args = {"query": "returns"} if name == "search_faq" else {}
            return SimpleNamespace(tool_calls=[{"name": name, "args": args}] if name else [], content="done")

    monkeypatch.setattr(supervisor, "get_llm", lambda: FakeLLM())
    monkeypatch.setattr(nodes, "search_faq", lambda query: {"found": True, "matches": [{"article_id": "FAQ-1", "answer": "Returns", "title": "Returns", "source": "faq", "similarity": 1.0}]})
    monkeypatch.setattr(nodes, "list_orders", lambda **kwargs: {"found": True, "orders": []})
    monkeypatch.setattr(nodes, "format_with_llm", lambda context, messages, **kwargs: "Combined answer")
    chat = graph.build_chat_graph(MemorySaver(), start_review=lambda _: None)
    updates = list(chat.stream({"messages": [{"role": "user", "content": "Returns and orders?"}]},
                               config=graph.thread_config("multi"), stream_mode="updates"))

    assert [next(iter(update)) for update in updates] == [
        "supervisor", "search_faq", "supervisor", "format_result",
    ]
    assert "FAQ-1" in prompts[1][1]["content"]
    assert updates[-1]["format_result"]["messages"][-1]["content"] == "Combined answer"
    assert chat.config["recursion_limit"] == 5


def test_tools_run_in_parallel_and_rejoin_once(monkeypatch):
    """Require all three branches to start before any can return."""
    barrier = Barrier(3, timeout=5)
    prompts = []
    calls = [
        {"name": "lookup_order", "args": {"order_id": "ORD-1"}},
        {"name": "lookup_order", "args": {"order_id": "ORD-2"}},
        {"name": "search_faq", "args": {"query": "returns"}},
    ]

    class FakeLLM:
        def bind_tools(self, _tools):
            return self

        def invoke(self, messages):
            prompts.append(messages)
            return SimpleNamespace(tool_calls=calls if len(prompts) == 1 else [], content="done")

    def lookup(order_id, **kwargs):
        barrier.wait()
        return {"found": True, "order_id": order_id}

    def faq(_query):
        barrier.wait()
        return {"found": True, "matches": [{"article_id": "FAQ-1", "answer": "Returns", "title": "Returns", "source": "faq", "similarity": 1.0}]}

    monkeypatch.setattr(supervisor, "get_llm", FakeLLM)
    monkeypatch.setattr(nodes, "lookup_order", lookup)
    monkeypatch.setattr(nodes, "search_faq", faq)
    monkeypatch.setattr(nodes, "format_with_llm", lambda context, messages, **kwargs: "Combined answer")
    chat = graph.build_chat_graph(MemorySaver(), start_review=lambda _: None)
    updates = list(chat.stream({"messages": [{"role": "user", "content": "Check two orders and returns"}]},
                               config=graph.thread_config("parallel"), stream_mode="updates"))

    names = [next(iter(update)) for update in updates]
    assert names[0] == "supervisor"
    assert sorted(names[1:4]) == ["lookup_order", "lookup_order", "search_faq"]
    assert names[4:] == ["supervisor", "format_result"]
    assert len(prompts) == 2
    assert all(value in prompts[1][1]["content"] for value in ("ORD-1", "ORD-2", "FAQ-1"))

    follow_up = list(chat.stream(
        {"messages": [{"role": "user", "content": "Thanks"}], "tool_results": None, "tool_attempts": {}},
        config=graph.thread_config("parallel"), stream_mode="updates",
    ))
    assert [next(iter(update)) for update in follow_up] == ["supervisor", "format_result"]
    assert follow_up[-1]["format_result"]["messages"][-1]["content"] == "done"


def test_tool_is_not_repeated_after_a_result(monkeypatch):
    """Finish after the first tool batch within the five-step limit."""
    class FakeLLM:
        def bind_tools(self, _tools):
            return self

        def invoke(self, _messages):
            return SimpleNamespace(tool_calls=[{"name": "search_faq", "args": {"query": "missing"}}])

    calls = []
    monkeypatch.setattr(supervisor, "get_llm", lambda: FakeLLM())
    monkeypatch.setattr(nodes, "search_faq", lambda query: calls.append(query) or {"found": False, "message": "Missing"})
    monkeypatch.setattr(nodes, "format_with_llm", lambda context, messages, **kwargs: "No approved answer")
    chat = graph.build_chat_graph(MemorySaver(), start_review=lambda _: None)
    updates = list(chat.stream({"messages": [{"role": "user", "content": "Missing?"}]},
                               config=graph.thread_config("retry"), stream_mode="updates"))

    assert len(calls) == 1
    assert [next(iter(update)) for update in updates].count("search_faq") == 1
    assert updates[-1]["format_result"]["messages"][-1]["content"]


def test_lookup_order_returns_to_supervisor(monkeypatch):
    """Let the supervisor inspect an order before formatting the reply."""
    calls = iter([{"name": "lookup_order", "args": {"order_id": "ORD-1"}}, None])

    class FakeLLM:
        def bind_tools(self, _tools):
            return self

        def invoke(self, _messages):
            call = next(calls)
            return SimpleNamespace(tool_calls=[call] if call else [], content="done")

    monkeypatch.setattr(supervisor, "get_llm", lambda: FakeLLM())
    monkeypatch.setattr(nodes, "lookup_order", lambda *args, **kwargs: {
        "found": True, "order_id": "ORD-1", "status": "shipped", "estimated_delivery_date": None,
    })
    monkeypatch.setattr(nodes, "format_with_llm", lambda context, messages: context)
    chat = graph.build_chat_graph(MemorySaver(), start_review=lambda _: None)
    updates = list(chat.stream({"messages": [{"role": "user", "content": "Check ORD-1"}]},
                               config=graph.thread_config("lookup"), stream_mode="updates"))

    assert [next(iter(update)) for update in updates] == [
        "supervisor", "lookup_order", "supervisor", "format_result",
    ]
    assert "ORD-1: shipped" in updates[-1]["format_result"]["messages"][-1]["content"]


def test_review_graph_is_separate():
    """Keep the ticket review graph independent of chat routing limits."""
    review = graph.build_review_graph(MemorySaver())
    assert "human_review" in review.nodes
    assert "supervisor" not in review.nodes
    assert not review.config or "recursion_limit" not in review.config


def test_supervisor_receives_only_current_message(monkeypatch):
    """Keep an earlier order ID out of the routing model input."""
    received = []

    class FakeLLM:
        def bind_tools(self, tools):
            return self

        def invoke(self, messages):
            received.extend(messages)
            return SimpleNamespace(tool_calls=[], content="Please provide your order ID.")

    monkeypatch.setattr(supervisor, "get_llm", FakeLLM)
    result = supervisor.supervisor_node({"messages": [
        {"role": "user", "content": "Check ORD-OLD"},
        {"role": "assistant", "content": "Shipped"},
        {"role": "user", "content": "Where is my order?"},
    ]})
    assert result["reply"] == "Please provide your order ID."
    assert len(received) == 2
    assert received[-1]["content"] == "Where is my order?"
