# Shero Support Bot Frontend

Streamlit web UI for **Shero Support Bot**. It communicates exclusively with the FastAPI backend over HTTP/NDJSON using `API_URL` (default `http://127.0.0.1:8000`) and maintains no local database. For module layout and integration details, see [ARCHITECTURE.md](./ARCHITECTURE.md).

## Overview

- **Customer portal (`/customer`)**: Login with persistent encrypted refresh cookies, multi-turn support chat (NDJSON streaming, FAQ source ID expanders, ticket escalation), and ticket tracking.
- **Reviewer portal (`/reviewer`)**: Login and **My Tickets** queue to inspect conversations, save drafts, and publish final decisions and replies.
- **Admin portal (`/admin`)**: Login and workspace views for **Tickets** (inspect, assign/reassign, audit), **Reviewers** (workload), **Re-ingestion** (upload FAQ CSV or re-ingest configured `faq.csv`), and **Evaluation** (run offline/live/expanded RAG evaluations and inspect saved reports).

## Prerequisites

- Python `3.11+` and [`uv`](https://docs.astral.sh/uv/) (managed from the [root project](../pyproject.toml))
- The FastAPI backend running on `http://127.0.0.1:8000` (override via `API_URL` in the root `.env`)

## Quick Start (from repo root)

```powershell
# 1. Install dependencies (if not already done)
uv sync
if (-not (Test-Path .env)) { Copy-Item .env.example .env }

# 2. Start the backend (in a separate terminal)
uv run uvicorn shero_backend.api.main:app --app-dir App-Backend/src --host 127.0.0.1 --port 8000 --reload

# 3. Start the Streamlit UI
uv run streamlit run App-Frontend/src/shero_frontend/app.py --server.port 8124
```

Set `API_URL` in the root `.env` if the backend runs on another host/port, and set a stable `COOKIE_SECRET_KEY` to enable encrypted refresh-cookie persistence across reloads.

## Using the UI

- **Customer**: `http://localhost:8124` (or `/customer`) — **Chat**, **Tickets**, and **Recents** conversation list with hover delete.
- **Reviewer**: `http://localhost:8124/reviewer` — **My Tickets** queue and reply publisher.
- **Admin**: `http://localhost:8124/admin` — **Tickets**, **Reviewers**, **Re-ingestion**, and **Evaluation** views.

## Tests & Lint (from repo root)

```powershell
uv run pytest App-Frontend/tests
uv run ruff check App-Frontend/src App-Frontend/tests
```

See [ARCHITECTURE.md](./ARCHITECTURE.md) for the module layout and backend integration details.
