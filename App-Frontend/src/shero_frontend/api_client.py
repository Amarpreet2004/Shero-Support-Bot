import json
import threading
from typing import Any
from urllib.parse import quote

import httpx

from shero_frontend.config import API_BASE_URL

_DEFAULT_HTTPX_CLIENT = httpx.Client
_CLIENT_LOCK = threading.Lock()
_SHARED_CLIENTS: dict[tuple[str, float], httpx.Client] = {}

_LOGIN_PATHS = {
    "customer": "/auth/login",
    "reviewer": "/auth/reviewer/login",
    "admin": "/admin/login",
}
_REFRESH_PATHS = {
    "customer": "/auth/refresh",
    "reviewer": "/auth/reviewer/refresh",
    "admin": "/admin/refresh",
}
_LOGOUT_PATHS = {
    "customer": "/auth/logout",
    "reviewer": "/auth/reviewer/logout",
    "admin": "/admin/logout",
}
_ME_PATHS = {
    "customer": "/auth/me",
    "reviewer": "/auth/reviewer/me",
}


def _get_client(base_url: str, timeout: float) -> httpx.Client:
    if httpx.Client is not _DEFAULT_HTTPX_CLIENT:
        return httpx.Client(base_url=base_url, timeout=timeout)
    cache_key = (base_url, timeout)
    with _CLIENT_LOCK:
        client = _SHARED_CLIENTS.get(cache_key)
        if client is None or client.is_closed:
            client = httpx.Client(base_url=base_url, timeout=timeout)
            _SHARED_CLIENTS[cache_key] = client
        return client


def _build_bearer_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def _parse_response(response: httpx.Response) -> dict[str, Any]:
    correlation_id = response.headers.get("X-Correlation-Id", "")
    try:
        data = response.json()
    except ValueError:
        data = {"message": response.text}

    if response.status_code >= 400:
        error_code = str(data.get("error_code", f"HTTP_{response.status_code}"))
        message = str(data.get("message", data.get("detail", "Request failed")))
        return {
            "ok": False,
            "status_code": response.status_code,
            "error_code": error_code,
            "message": message,
            "correlation_id": correlation_id,
        }

    if isinstance(data, dict):
        result: dict[str, Any] = dict(data)
        result["ok"] = True
        result["correlation_id"] = correlation_id
        return result

    return {"ok": True, "data": data, "correlation_id": correlation_id}


def _request(
    method: str,
    path: str,
    base_url: str,
    timeout: float,
    headers: dict[str, str] | None = None,
    json_payload: dict[str, Any] | None = None,
    params: dict[str, str] | None = None,
    connection_error_message: str | None = None,
) -> dict[str, Any]:
    try:
        client = _get_client(base_url, timeout)
        response = client.request(
            method,
            path,
            headers=headers,
            json=json_payload,
            params=params,
        )
        return _parse_response(response)
    except httpx.HTTPError as exc:
        message = str(exc)
        if connection_error_message is not None:
            message = f"{connection_error_message}: {type(exc).__name__}"
        return {"ok": False, "error_code": "CONNECTION_ERROR", "message": message}


def check_health(base_url: str = API_BASE_URL, timeout: float = 5.0) -> dict[str, Any]:
    return _request(
        "GET",
        "/health",
        base_url=base_url,
        timeout=timeout,
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def register_user(
    user_name: str,
    user_email: str,
    password: str,
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    return _request(
        "POST",
        "/auth/register",
        base_url=base_url,
        timeout=timeout,
        json_payload={
            "user_name": user_name.strip(),
            "user_email": user_email.strip(),
            "password": password,
        },
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def login_user(
    user_name: str,
    password: str,
    portal: str = "customer",
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    path = _LOGIN_PATHS.get(portal, "/auth/login")
    return _request(
        "POST",
        path,
        base_url=base_url,
        timeout=timeout,
        json_payload={
            "user_name": user_name.strip(),
            "password": password,
        },
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def refresh_access_token(
    refresh_token: str,
    portal: str = "customer",
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    path = _REFRESH_PATHS.get(portal, "/auth/refresh")
    return _request(
        "POST",
        path,
        base_url=base_url,
        timeout=timeout,
        json_payload={"refresh_token": refresh_token},
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def logout_user(
    access_token: str,
    portal: str = "customer",
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    path = _LOGOUT_PATHS.get(portal, "/auth/logout")
    return _request(
        "POST",
        path,
        base_url=base_url,
        timeout=timeout,
        headers=_build_bearer_headers(access_token),
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def get_current_user(
    access_token: str,
    portal: str = "customer",
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    path = _ME_PATHS.get(portal, "/auth/me")
    return _request(
        "GET",
        path,
        base_url=base_url,
        timeout=timeout,
        headers=_build_bearer_headers(access_token),
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def list_conversations(
    access_token: str,
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    return _request(
        "GET",
        "/conversations",
        base_url=base_url,
        timeout=timeout,
        headers=_build_bearer_headers(access_token),
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def get_conversation_messages(
    access_token: str,
    conversation_id: str,
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    safe_id = quote(conversation_id, safe="")
    return _request(
        "GET",
        f"/conversations/{safe_id}/messages",
        base_url=base_url,
        timeout=timeout,
        headers=_build_bearer_headers(access_token),
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def delete_conversation(
    access_token: str,
    conversation_id: str,
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    safe_id = quote(conversation_id, safe="")
    return _request(
        "DELETE",
        f"/conversations/{safe_id}",
        base_url=base_url,
        timeout=timeout,
        headers=_build_bearer_headers(access_token),
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def stream_chat_message(
    access_token: str,
    message: str,
    conversation_id: str | None = None,
    base_url: str = API_BASE_URL,
    timeout: float = 120.0,
):
    payload: dict[str, Any] = {"message": message, "stream": True}
    if conversation_id:
        payload["conversation_id"] = conversation_id
    try:
        client = _get_client(base_url, timeout)
        with client.stream(
            "POST",
            "/chat",
            headers=_build_bearer_headers(access_token),
            json=payload,
        ) as response:
            correlation_id = response.headers.get("X-Correlation-Id", "")
            if response.status_code >= 400:
                body = response.read().decode("utf-8", errors="replace")
                yield {
                    "event": "failed",
                    "error_code": f"HTTP_{response.status_code}",
                    "error": body or "Request failed",
                    "correlation_id": correlation_id,
                }
                return
            for line in response.iter_lines():
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict):
                    if correlation_id and "correlation_id" not in event:
                        event["correlation_id"] = correlation_id
                    yield event
    except httpx.HTTPError as exc:
        yield {
            "event": "failed",
            "error_code": "CONNECTION_ERROR",
            "error": f"Cannot reach backend at {base_url}: {type(exc).__name__}",
        }


def send_chat_message(
    access_token: str,
    message: str,
    conversation_id: str | None = None,
    base_url: str = API_BASE_URL,
    timeout: float = 60.0,
) -> dict[str, Any]:
    if conversation_id:
        safe_id = quote(conversation_id, safe="")
        return _request(
            "POST",
            f"/conversations/{safe_id}/messages",
            base_url=base_url,
            timeout=timeout,
            headers=_build_bearer_headers(access_token),
            json_payload={"message": message},
            connection_error_message=f"Cannot reach backend at {base_url}",
        )
    return _request(
        "POST",
        "/chat",
        base_url=base_url,
        timeout=timeout,
        headers=_build_bearer_headers(access_token),
        json_payload={"message": message},
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def create_ticket(
    access_token: str,
    conversation_id: str,
    order_id: str | None = None,
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    payload: dict[str, Any] = {"conversation_id": conversation_id}
    if order_id and order_id.strip():
        payload["order_id"] = order_id.strip().upper()
    return _request(
        "POST",
        "/tickets",
        base_url=base_url,
        timeout=timeout,
        headers=_build_bearer_headers(access_token),
        json_payload=payload,
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def list_customer_tickets(
    access_token: str,
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    return _request(
        "GET",
        "/tickets",
        base_url=base_url,
        timeout=timeout,
        headers=_build_bearer_headers(access_token),
        connection_error_message=f"Cannot reach backend at {base_url}",
    )


def get_customer_ticket(
    access_token: str,
    ticket_id: str,
    base_url: str = API_BASE_URL,
    timeout: float = 15.0,
) -> dict[str, Any]:
    safe_id = quote(ticket_id, safe="")
    return _request(
        "GET",
        f"/tickets/{safe_id}",
        base_url=base_url,
        timeout=timeout,
        headers=_build_bearer_headers(access_token),
        connection_error_message=f"Cannot reach backend at {base_url}",
    )
