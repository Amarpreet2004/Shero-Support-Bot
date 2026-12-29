# Streamlit frontend

This is the Streamlit web UI for **Shero Support Bot**. It communicates with the FastAPI backend over HTTP using `API_URL` (default `http://127.0.0.1:8000`) and maintains no local database.

## Status

- **Customer portal (`/customer`)**: Login with persistent refresh cookies, multi-turn support chat (`/chat`, `/conversations`, `/conversations/{id}/messages`, `DELETE /conversations/{id}`), FAQ source ID expanders, ticket escalation, and ticket tracking (`/tickets`).
- **Reviewer (`/reviewer`) & Admin (`/admin`) portals**: Login and dashboard placeholders wired; queue views are next.
- **Chat transport**: Currently uses synchronous JSON requests. NDJSON streaming is planned in an upcoming commit.

## Setup

From the repository root, install dependencies with `uv` (or your Python environment):

```powershell
uv sync
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set `API_URL` in the root `.env` if the backend is not at `http://127.0.0.1:8000`. Backend configuration and startup are in the [project README](../README.md).

## Run

Start the backend, then run Streamlit from the repository root:

```powershell
uv run streamlit run App-Frontend/src/shero_frontend/app.py
```

Open `http://localhost:8501` and press `Ctrl+C` to stop Streamlit.

## Tests & Lint

```powershell
uv run pytest App-Frontend/tests/
uv run ruff check App-Frontend/src/
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the module layout and backend integration details.
