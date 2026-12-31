import httpx
import json
from base64 import urlsafe_b64encode
from types import SimpleNamespace

import pytest

from shero_frontend import auth_session
from shero_frontend.api_client import (
    check_health,
    create_ticket,
    get_current_user,
    login_user,
    list_customer_orders,
    logout_user,
    register_user,
    stream_chat_message,
)


def _mock_client(handler):
    transport = httpx.MockTransport(handler)
    original_client = httpx.Client

    def factory(*args, **kwargs):
        kwargs["transport"] = transport
        return original_client(*args, **kwargs)

    return factory


def test_check_health_ok(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/health"
        return httpx.Response(200, json={"status": "ok"})

    monkeypatch.setattr(httpx, "Client", _mock_client(handler))
    result = check_health(base_url="http://testserver")
    assert result["ok"] is True
    assert result["status"] == "ok"


def test_login_user_all_portals(monkeypatch):
    seen_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_paths.append(request.url.path)
        return httpx.Response(
            200,
            json={"access_token": "tok-123", "refresh_token": "ref-456", "token_type": "bearer"},
        )

    monkeypatch.setattr(httpx, "Client", _mock_client(handler))
    customer_res = login_user("alice", "secret123", portal="customer", base_url="http://testserver")
    admin_res = login_user("admin", "secret123", portal="admin", base_url="http://testserver")
    reviewer_res = login_user("rev", "secret123", portal="reviewer", base_url="http://testserver")

    assert customer_res["ok"] is True
    assert admin_res["ok"] is True
    assert reviewer_res["ok"] is True
    assert seen_paths == ["/auth/login", "/admin/login", "/auth/reviewer/login"]


def test_login_user_error_response(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"detail": "Invalid or expired credentials"})

    monkeypatch.setattr(httpx, "Client", _mock_client(handler))
    result = login_user("alice", "wrong", base_url="http://testserver")
    assert result["ok"] is False
    assert result["status_code"] == 401
    assert "Invalid" in result["message"]


@pytest.mark.parametrize(("portal", "path"), [
    ("customer", "/auth/refresh"),
    ("reviewer", "/auth/reviewer/refresh"),
    ("admin", "/admin/refresh"),
])
def test_expired_access_uses_and_rotates_saved_refresh_token(monkeypatch, portal, path):
    """Send only the saved refresh token and use the replacement before the next request."""
    expired = urlsafe_b64encode(b'{"exp":0}').decode().rstrip("=")
    fresh = urlsafe_b64encode(b'{"exp":4102444800}').decode().rstrip("=")
    state = {"portal": portal, "access_token": f"header.{expired}.sig", "refresh_token": "saved"}
    new_access = f"header.{fresh}.sig"
    calls, cookies = [], []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path == path:
            assert "Authorization" not in request.headers
            assert json.loads(request.content) == {"refresh_token": "saved"}
            return httpx.Response(200, json={"access_token": new_access, "refresh_token": "rotated"})
        assert request.headers["Authorization"] == f"Bearer {new_access}"
        return httpx.Response(200, json={"id": "user-1"})

    monkeypatch.setattr(httpx, "Client", _mock_client(handler))
    monkeypatch.setattr(auth_session, "st", SimpleNamespace(session_state=state))
    monkeypatch.setattr(auth_session, "save_refresh_cookie", lambda **values: cookies.append(values))
    token = auth_session.current_access_token()
    assert get_current_user(token, base_url="http://testserver")["ok"]
    assert auth_session.current_access_token() == new_access
    assert state["refresh_token"] == "rotated"
    assert cookies == [{"refresh_token": "rotated", "portal": portal}]
    assert calls == [path, "/auth/me"]


def test_get_current_user_and_logout(monkeypatch):
    seen_requests: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append((request.url.path, request.headers.get("Authorization", "")))
        if request.url.path == "/auth/me":
            return httpx.Response(200, json={"id": 1, "user_name": "alice", "role": "user"})
        return httpx.Response(200, json={"message": "Logged out"})

    monkeypatch.setattr(httpx, "Client", _mock_client(handler))
    me_res = get_current_user("tok-123", portal="customer", base_url="http://testserver")
    out_res = logout_user("tok-123", portal="admin", base_url="http://testserver")

    assert me_res["ok"] is True
    assert me_res["user_name"] == "alice"
    assert out_res["ok"] is True
    assert seen_requests == [
        ("/auth/me", "Bearer tok-123"),
        ("/admin/logout", "Bearer tok-123"),
    ]


def test_register_user_connection_error(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(httpx, "Client", _mock_client(handler))
    result = register_user("alice", "alice@example.com", "password123", base_url="http://testserver")
    assert result["ok"] is False
    assert result["error_code"] == "CONNECTION_ERROR"


def test_fallback_ticket_sends_customer_details(monkeypatch):
    """Include the prompted category and description in ticket creation."""
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/tickets"
        assert json.loads(request.content) == {
            "conversation_id": "con-1", "category": "Product issue",
            "description": "My damaged mug arrived with a broken handle",
        }
        return httpx.Response(201, json={"id": "ticket-1"})

    monkeypatch.setattr(httpx, "Client", _mock_client(handler))
    result = create_ticket("token", "con-1", category="Product issue",
                           description="My damaged mug arrived with a broken handle",
                           base_url="http://testserver")
    assert result["id"] == "ticket-1"


def test_list_customer_orders_for_ticket_dropdown(monkeypatch):
    """Load owned order options through the authenticated orders endpoint."""
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/orders"
        assert request.headers["Authorization"] == "Bearer token"
        return httpx.Response(200, json=[{"order_id": "ORD-0001", "product_name": "Mug"}])

    monkeypatch.setattr(httpx, "Client", _mock_client(handler))
    response = list_customer_orders("token", base_url="http://testserver")
    assert response["data"] == [{"order_id": "ORD-0001", "product_name": "Mug"}]


def test_ticket_confirmation_stream_sends_order_id(monkeypatch):
    """Pass the dropdown selection to chat ticket confirmation."""
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/chat"
        assert json.loads(request.content) == {
            "message": "yes", "stream": True, "conversation_id": "con-1",
            "order_id": "ORD-0001",
        }
        return httpx.Response(200, text='{"event":"completed","answer":"created"}\n')

    monkeypatch.setattr(httpx, "Client", _mock_client(handler))
    events = list(stream_chat_message("token", "yes", "con-1",
                                      base_url="http://testserver", order_id="ORD-0001"))
    assert events[0]["answer"] == "created"
