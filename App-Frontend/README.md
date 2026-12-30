# Streamlit frontend

This is the Streamlit web UI for **Shero Support Bot**. It communicates with the FastAPI backend over HTTP using `API_URL` (default `http://127.0.0.1:8000`) and maintains no local database.

## Status

- **Customer portal (`/customer`)**: Login with persistent refresh cookies, multi-turn support chat (`/chat`, `/conversations`, `/conversations/{id}/messages`, `DELETE /conversations/{id}`), FAQ source ID expanders, ticket escalation, and ticket tracking (`/tickets`).
- **Reviewer (`/reviewer`) & Admin (`/admin`) portals**: Login and dashboard placeholders wired; queue views are next.
- **Chat transport**: Uses backend NDJSON streaming for chat progress and completed responses.

## Setup

From the repository root, install dependencies with `uv` (or your Python environment):

```powershell
uv sync
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set `API_URL` in the root `.env` if the backend is not at `http://127.0.0.1:8000`. Set a stable `COOKIE_SECRET_KEY` to enable encrypted refresh-cookie persistence across reloads. Backend configuration and startup are in the [project README](../README.md).

## Run

Start the backend on port **8000** in a separate terminal from the repository root:

```powershell
uv run uvicorn shero_backend.api.main:app --app-dir App-Backend/src --host 127.0.0.1 --port 8000 --reload
```

Set `API_URL=http://127.0.0.1:8000` in the root `.env`. If you change the backend port, update `API_URL` to match and restart the services. Then run Streamlit on port **8124** in another terminal:

```powershell
uv run streamlit run App-Frontend/src/shero_frontend/app.py --server.port 8124
```

Open `http://localhost:8124` for the customer portal. Open `http://localhost:8124/admin` or `http://localhost:8124/reviewer` directly for those login pages; navigation is hidden and their dashboards are placeholders. Press `Ctrl+C` to stop Streamlit.

## Tests & Lint

```powershell
uv run pytest App-Frontend/tests/
uv run ruff check App-Frontend/src/
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the module layout and backend integration details.
