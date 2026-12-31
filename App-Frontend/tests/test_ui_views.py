from shero_frontend.helpers import format_label, format_timestamp, status_badge_style
from shero_frontend.views.login_view import _save_auth_session


def test_ticket_order_dropdown_includes_no_order(monkeypatch):
    """Show owned orders and allow tickets unrelated to an order."""
    import shero_frontend.views.chat_view as chat_view

    seen = {}

    class FakeStreamlit:
        def selectbox(self, label, options, **kwargs):
            seen["label"] = label
            seen["options"] = options
            seen["display"] = kwargs["format_func"]("ORD-0001")
            seen["index"] = kwargs["index"]
            return "ORD-0001"

    monkeypatch.setattr(chat_view, "st", FakeStreamlit())
    monkeypatch.setattr(chat_view, "list_customer_orders", lambda **kwargs: {
        "ok": True, "data": [{"order_id": "ORD-0001", "product_name": "Mug"}],
    })
    monkeypatch.setattr(chat_view, "record_correlation_id", lambda response: None)
    assert chat_view._select_ticket_order("token", "test-order") == "ORD-0001"
    assert seen == {"label": "Order ID (optional)", "options": [None, "ORD-0001"],
                    "display": "ORD-0001 — Mug", "index": 0}
    chat_view._select_ticket_order("token", "test-order-2", "ORD-0001")
    assert seen["index"] == 1


def test_chat_ticket_confirmation_uses_order_dropdown(monkeypatch):
    """Send the selected order with a chat-drafted ticket confirmation."""
    import shero_frontend.views.chat_view as chat_view

    class FakeForm:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    class FakeStreamlit:
        def form(self, key):
            return FakeForm()

        def form_submit_button(self, label, **kwargs):
            return label == "Submit ticket"

    monkeypatch.setattr(chat_view, "st", FakeStreamlit())
    monkeypatch.setattr(chat_view, "_select_ticket_order", lambda *args: "ORD-0001")
    assert chat_view._render_chat_ticket_confirmation("token", "message-1") == ("yes", "ORD-0001")


def test_format_label_and_timestamp():
    assert format_label("under_review") == "Under review"
    assert format_label("") == "Unknown"
    assert format_timestamp("2026-01-15T10:30:00Z") == "2026-01-15 10:30 UTC"
    assert format_timestamp("") == "Unknown"


def test_status_badge_style():
    color, _ = status_badge_style("approved")
    assert color == "green"
    color, _ = status_badge_style("pending")
    assert color == "orange"
    color, _ = status_badge_style("rejected")
    assert color == "red"


def test_save_auth_session_sets_portal_view(monkeypatch):
    fake_state: dict[str, object] = {}
    import shero_frontend.views.login_view as login_view_mod

    class FakeStreamlit:
        session_state = fake_state

    monkeypatch.setattr(login_view_mod, "st", FakeStreamlit())

    _save_auth_session("customer", "tok-c", "ref-c", {"user_name": "alice"})
    assert fake_state["portal"] == "customer"
    assert fake_state["access_token"] == "tok-c"
    assert fake_state["active_view"] == "chat"

    _save_auth_session("admin", "tok-a", "ref-a", {"user_name": "admin"})
    assert fake_state["portal"] == "admin"
    assert fake_state["active_view"] == "admin"

    _save_auth_session("reviewer", "tok-r", "ref-r", {"user_name": "rev"})
    assert fake_state["portal"] == "reviewer"
    assert fake_state["active_view"] == "reviewer"
