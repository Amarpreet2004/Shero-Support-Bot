# Shero Support Bot — Frontend System Architecture

## 1. System Overview

`shero_frontend` is the **Streamlit Web UI** for **Shero Support Bot**, an e-commerce AI customer support platform. It provides role-based portals for **Customer**, **Reviewer**, and **Admin**, communicating exclusively with the FastAPI backend over HTTP/NDJSON via [`api_client.py`](./src/shero_frontend/api_client.py) using bearer-token authentication and encrypted refresh-token cookies.

```mermaid
flowchart TD
    User["User (Customer / Reviewer / Admin)"] --> App["Streamlit App Shell (st.navigation & Sidebar)"]

    subgraph Customer["Customer Portal"]
        Chat["Chat View"]
        Tickets["Tickets View"]
    end

    subgraph Reviewer["Reviewer Portal"]
        RevTickets["Reviewer Tickets View"]
    end

    subgraph Admin["Admin Portal"]
        AdmTickets["Admin Tickets View"]
        AdmWorkload["Reviewer Workload View"]
        AdmReingest["FAQ Re-ingestion View"]
        AdmEval["RAG Evaluation View"]
    end

    App --> Customer
    App --> Reviewer
    App --> Admin
    Customer --> API["FastAPI Backend"]
    Reviewer --> API
    Admin --> API
```

---

## 2. Package & Module Layout ([App-Frontend/src/shero_frontend/](./src/shero_frontend/))

```text
App-Frontend/
├── assets/
│   └── logo.svg                     # Static brand logo asset
├── src/shero_frontend/
│   ├── components/
│   │   ├── chat_messages.py         # Shared chat bubble/message styles
│   │   └── sidebar.py               # Role-aware navigation, Recents list, user footer, health check
│   ├── views/
│   │   ├── login_view.py            # Shared login view for Customer, Reviewer, and Admin portals
│   │   ├── chat_view.py             # Customer multi-turn chat, sources, and ticket escalation
│   │   ├── tickets_view.py          # Customer ticket list, creation, and detail view
│   │   ├── reviewer_tickets_view.py # Reviewer queue, drafts, and reply publisher
│   │   ├── admin_tickets_view.py    # Admin ticket list, inspection, assignment, and audit logs
│   │   ├── admin_workload_view.py   # Admin active reviewer workload overview
│   │   ├── admin_reingest_view.py   # Admin FAQ CSV preview, upload, and re-ingestion
│   │   └── admin_eval_view.py       # Admin RAG evaluation runner and saved reports
│   ├── api_client.py                # httpx wrapper for all FastAPI backend endpoints
│   ├── app.py                       # Streamlit entrypoint, st.navigation routing, session restore
│   ├── auth_cookie.py               # Encrypted refresh-token cookie storage
│   ├── cache.py                     # ThreadPoolExecutor for non-blocking streamed chat
│   ├── config.py                    # Root .env loading, API_URL, and portal/role labels
│   └── helpers.py                   # Formatting, status badges, correlation IDs, error toasts
└── tests/
    ├── test_api_client.py           # Offline httpx.MockTransport tests for API client
    └── test_ui_views.py             # Offline tests for UI helpers and login session helpers
```

| Module | Responsibility | Key Files |
|---|---|---|
| Root App & Config | `st.navigation` routing (`/customer`, `/reviewer`, `/admin`), cookie restore, root `.env` & API URL config | [`app.py`](./src/shero_frontend/app.py), [`config.py`](./src/shero_frontend/config.py) |
| Auth Cookies | Save, load, and clear encrypted refresh-token cookies when `COOKIE_SECRET_KEY` is configured | [`auth_cookie.py`](./src/shero_frontend/auth_cookie.py) |
| Background Chat | Executor for non-blocking streamed chat requests | [`cache.py`](./src/shero_frontend/cache.py) |
| HTTP Client | `httpx` wrapper for auth, chat, conversations, tickets, reviewer, admin, FAQ index, evaluations, and `/health` | [`api_client.py`](./src/shero_frontend/api_client.py) |
| UI Helpers | Label/timestamp formatting, ticket status badge styling, correlation ID tracking, error toasts, and header titles | [`helpers.py`](./src/shero_frontend/helpers.py) |
| [`components/`](./src/shero_frontend/components/) | Role-aware sidebar navigation, Recents list with hover delete, user footer, live health check, and shared chat message styles | [`sidebar.py`](./src/shero_frontend/components/sidebar.py), [`chat_messages.py`](./src/shero_frontend/components/chat_messages.py) |
| [`views/`](./src/shero_frontend/views/) | Auth, Customer, Reviewer, and Admin workspace views | [`login_view.py`](./src/shero_frontend/views/login_view.py), [`chat_view.py`](./src/shero_frontend/views/chat_view.py), [`tickets_view.py`](./src/shero_frontend/views/tickets_view.py), [`reviewer_tickets_view.py`](./src/shero_frontend/views/reviewer_tickets_view.py), [`admin_tickets_view.py`](./src/shero_frontend/views/admin_tickets_view.py), [`admin_workload_view.py`](./src/shero_frontend/views/admin_workload_view.py), [`admin_reingest_view.py`](./src/shero_frontend/views/admin_reingest_view.py), [`admin_eval_view.py`](./src/shero_frontend/views/admin_eval_view.py) |
| [`assets/`](./assets/) | Static visual assets | [`logo.svg`](./assets/logo.svg) |

---

## 3. Data & Persistence

- **Backend-Owned Persistence**: Conversations, messages, tickets, audit logs, and evaluation reports are stored by the backend and accessed over HTTP via [`api_client.py`](./src/shero_frontend/api_client.py). The frontend maintains no local database.
- **Configuration ([`config.py`](./src/shero_frontend/config.py))**: Loads root `.env` and sets `API_BASE_URL` from `API_URL` (default `http://127.0.0.1:8000`).

---

## 4. UI Workspaces & Views

1. **Shell & Sidebar ([`app.py`](./src/shero_frontend/app.py), [`components/sidebar.py`](./src/shero_frontend/components/sidebar.py))**:
   - Hidden `st.navigation` routes for `/customer` (default), `/reviewer`, and `/admin`.
   - Role-specific navigation buttons, **Recents** conversation list with hover-revealed delete buttons (customer portal), bottom-pinned user/logout footer, and a `10s` fragment health check (`GET /health`).
2. **Customer Portal (`/customer`)**:
   - **Chat ([`chat_view.py`](./src/shero_frontend/views/chat_view.py))**: Multi-turn Q&A with NDJSON streaming, right-aligned user bubbles, FAQ `Sources` expanders, and an **Escalate to Support Ticket** dialog pinned above `st.chat_input()`.
   - **Tickets ([`tickets_view.py`](./src/shero_frontend/views/tickets_view.py))**: Ticket list (`GET /tickets`), create-ticket dialog (`POST /tickets`), and ticket detail panel showing published `decision` and `reply` only.
3. **Reviewer Portal (`/reviewer`)**:
   - **My Tickets ([`reviewer_tickets_view.py`](./src/shero_frontend/views/reviewer_tickets_view.py))**: Filter assigned/unassigned tickets, inspect full conversations, save drafts, and publish final decisions and replies (`POST /reviewer/tickets/{ticket_id}/publish`).
4. **Admin Portal (`/admin`)**:
   - **Tickets ([`admin_tickets_view.py`](./src/shero_frontend/views/admin_tickets_view.py))**: List and inspect all tickets, view conversation history and audit logs, and assign/reassign tickets to active reviewers.
   - **Reviewers ([`admin_workload_view.py`](./src/shero_frontend/views/admin_workload_view.py))**: Active reviewer list and open-ticket workload overview.
   - **Re-ingestion ([`admin_reingest_view.py`](./src/shero_frontend/views/admin_reingest_view.py))**: Preview and upload an FAQ CSV (`POST /admin/faq-index`) or re-ingest the configured `faq.csv` (`POST /admin/faq-index/reingest`).
   - **Evaluation ([`admin_eval_view.py`](./src/shero_frontend/views/admin_eval_view.py))**: Trigger `offline`, `live`, or `expanded` RAG evaluations (`POST /admin/evaluations/run`) and inspect saved reports (`GET /admin/evaluations/reports`).

---

## 5. Backend Integration

- **Authentication**: Bearer access tokens in `Authorization` headers; refresh tokens are encrypted in cookies when `COOKIE_SECRET_KEY` is configured (`auth_cookie.py`).
- **Error Handling**: `_parse_response` normalises HTTP errors, `{error_code, message}` payloads, and connection failures into result dictionaries surfaced as toast notifications (`render_api_error`).
- **Streaming**: The chat view submits `stream: true` to `/chat`, consumes NDJSON progress/completion events in a background executor, and renders progress in Streamlit.

---

## 6. Testing ([`tests/`](./tests/))

Tests run offline without a live backend or Streamlit server:

```powershell
uv run pytest App-Frontend/tests
uv run ruff check App-Frontend/src App-Frontend/tests
```

1. **API Client ([`test_api_client.py`](./tests/test_api_client.py))** — Uses `httpx.MockTransport` to verify auth, chat, conversation, and error handling helpers.
2. **UI Views ([`test_ui_views.py`](./tests/test_ui_views.py))** — Tests UI helper functions and login session helpers.
