import httpx
from shero_frontend.api_client import (
    check_health,
    get_current_user,
    login_user,
    logout_user,
    register_user,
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
