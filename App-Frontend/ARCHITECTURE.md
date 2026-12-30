# Shero Support Bot — Frontend System Architecture

## 1. System Overview

`shero_frontend` is the **Streamlit Web UI** for **Shero Support Bot**, an e-commerce AI customer support chatbot. It communicates exclusively with the FastAPI backend over HTTP via [`api_client.py`](./src/shero_frontend/api_client.py) using bearer-token authentication and refresh-token cookies.

```mermaid
flowchart TD
    User["User (Customer / Reviewer / Admin)"] --> App["Streamlit App Shell (st.navigation & Sidebar)"]

    subgraph Views["Workspace Views"]
        Login["Login View"]
        Chat["Chat View"]
        Tickets["Tickets View"]
    end

    App --> Views
    Views --> API["FastAPI Backend"]
```

---

## 2. Package & Module Layout ([App-Frontend/src/shero_frontend/](./src/shero_frontend/))

| Module | Responsibility | Key Files |
|---|---|---|
| Root App & Config | `st.navigation` routing (`/customer`, `/reviewer`, `/admin`), cookie restore, root `.env` & API URL config | [`app.py`](./src/shero_frontend/app.py), [`config.py`](./src/shero_frontend/config.py) |
| Auth Cookies | Save, load, and clear encrypted refresh-token cookies when `COOKIE_SECRET_KEY` is configured | [`auth_cookie.py`](./src/shero_frontend/auth_cookie.py) |
| Background chat | Executor for non-blocking streamed chat requests | [`cache.py`](./src/shero_frontend/cache.py) |
| HTTP Client | `httpx` wrapper for auth, chat, conversations, tickets, and `/health` | [`api_client.py`](./src/shero_frontend/api_client.py) |
| UI Helpers | Label/timestamp formatting, ticket status badge styling, correlation ID tracking, error toasts, and header titles | [`helpers.py`](./src/shero_frontend/helpers.py) |
| [`components/`](./src/shero_frontend/components/) | Sidebar navigation, Recents list with delete button, user footer, CSS text header, and live health check | [`sidebar.py`](./src/shero_frontend/components/sidebar.py) |
| [`views/`](./src/shero_frontend/views/) | Login, customer support chat, and customer ticket tracking views | [`login_view.py`](./src/shero_frontend/views/login_view.py), [`chat_view.py`](./src/shero_frontend/views/chat_view.py), [`tickets_view.py`](./src/shero_frontend/views/tickets_view.py) |

---

## 3. Data & Persistence

- **Backend-Owned Persistence**: Conversations, messages, and support tickets are stored by the backend and accessed over HTTP via [`api_client.py`](./src/shero_frontend/api_client.py). The frontend maintains no local database.
- **Configuration ([`config.py`](./src/shero_frontend/config.py))**: Loads root `.env` and sets `API_BASE_URL` from `API_URL` (default `http://127.0.0.1:8000`).

---

## 4. UI Workspaces & Views

1. **Shell & Sidebar ([`app.py`](./src/shero_frontend/app.py), [`components/sidebar.py`](./src/shero_frontend/components/sidebar.py))**:
   - Hidden `st.navigation` routes for `/customer`, `/reviewer`, and `/admin`.
   - Sidebar uses a CSS `::before` text header (`Shero Support Bot`, minimum width `312px`), **Chat / Tickets** navigation, **Recents** conversation list with hover-revealed delete buttons, bottom-pinned user/logout footer, and a `10s` fragment health check (`GET /health`).
2. **Customer Support Chat ([`chat_view.py`](./src/shero_frontend/views/chat_view.py))**:
   - Centered empty state with no header title; active conversations display the conversation title in the top header.
   - Multi-turn Q&A with right-aligned user bubbles, FAQ `Sources` expanders, and an **Escalate to Support Ticket** dialog pinned above `st.chat_input()` via `st.bottom`.
3. **Reviewer and admin portals**: `/reviewer` and `/admin` have login and session handling, but show dashboard placeholders; their ticket management interfaces are not implemented.
4. **Customer Tickets ([`tickets_view.py`](./src/shero_frontend/views/tickets_view.py))**:
   - Ticket list (`GET /tickets`), create-ticket dialog (`POST /tickets`), and ticket detail panel showing published `decision` and `reply` only.

---

## 5. Backend Integration

- **Authentication**: Bearer access tokens in `Authorization` headers; refresh tokens are encrypted in cookies when `COOKIE_SECRET_KEY` is configured (`auth_cookie.py`).
- **Error Handling**: `_parse_response` normalises HTTP errors, `{error_code, message}` payloads, and connection failures into result dictionaries surfaced as toast notifications (`render_api_error`).
- **Streaming**: The chat view submits `stream: true` to `/chat`, consumes NDJSON progress/completion events in a background executor, and renders progress in Streamlit.

---

## 6. Testing ([`tests/`](./tests/))

Tests run offline without a live backend or Streamlit server:

1. **API Client ([`test_api_client.py`](./tests/test_api_client.py))** — Uses `httpx.MockTransport` to verify auth, chat, conversation, and error handling helpers.
2. **UI Views ([`test_ui_views.py`](./tests/test_ui_views.py))** — Tests UI helper functions and login session helpers.
