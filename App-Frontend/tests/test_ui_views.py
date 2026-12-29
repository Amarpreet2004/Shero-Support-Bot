from shero_frontend.helpers import format_label, format_timestamp, status_badge_style
from shero_frontend.views.login_view import _save_auth_session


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
    assert fake_state["active_view"] == "customer"

    _save_auth_session("admin", "tok-a", "ref-a", {"user_name": "admin"})
    assert fake_state["portal"] == "admin"
    assert fake_state["active_view"] == "admin"

    _save_auth_session("reviewer", "tok-r", "ref-r", {"user_name": "rev"})
    assert fake_state["portal"] == "reviewer"
    assert fake_state["active_view"] == "reviewer"
