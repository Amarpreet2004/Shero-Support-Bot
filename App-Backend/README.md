# Backend

The backend is a FastAPI service with SQLite-backed accounts, conversations,
orders, and tickets. Chat responses are handled by the LangGraph agent, which
can search FAQs in Chroma, look up customer orders, and start ticket workflows.
The separate Streamlit frontend supports customer chat and ticket tracking; admin
and reviewer dashboard views are currently placeholders (see the [frontend README](../App-Frontend/README.md)).

## Run the project

Run commands from the repository root. Use Python 3.11+ and install dependencies
in a virtual environment.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

### Bash (Linux/macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
[ -f .env ] || cp .env.example .env
```

Configure the repository-root `.env`:

- `JWT_SECRET_KEY`: a unique random secret of at least 32 characters.
- `ADMIN_USERNAME` and `ADMIN_PASSWORD`: admin login credentials.
- `GOOGLE_API_KEY`: required for FAQ embeddings and Gemini-backed agent replies.
- `SUPPORT_LLM_MODEL`: optional model setting.
- `API_URL`: optional frontend API URL; defaults to `http://127.0.0.1:8000`.
- `COOKIE_SECRET_KEY`: stable frontend secret for encrypted persistent refresh cookies.

### 1. Prepare the database

When the model is unavailable, chat uses the incoming model-free fallback.

For a fresh setup with embedding API access, run:

```bash
python App-Backend/scripts/ingest_all.py
```

This initializes the SQLite schema, inserts only missing synthetic CSV rows,
and indexes `faq.csv` into Chroma only if the FAQ collection is empty. Reruns
do not duplicate SQLite IDs or re-embed a populated FAQ collection. Backend
startup creates the schema, but does not seed data or ingest FAQs.

For an offline-only initial setup without embedding API access, run:

```bash
python App-Backend/scripts/ingest_all.py --skip-faq-index
```

This seeds SQLite and skips Chroma indexing; it does not delete an existing
index. Offline keyword FAQ search uses the local index when available and reads
the configured CSV otherwise. Run the normal ingestion command later when Gemini
embeddings are available to build an empty index. The backend and
SQLite must still be running and accessible to the frontend.

The SQLite database is `App-Backend/data/shero_support.db`; Chroma data is in
`App-Backend/data/faq_index`. To reset SQLite, stop the backend and run
`python App-Backend/scripts/reset_all.py`, then rerun `ingest_all.py` with or
without `--skip-faq-index` as appropriate. Reset deletes SQLite data and does not
remove the Chroma index. Startup creates missing tables but does not update an
existing database schema; reset and re-ingest an outdated schema before use.

### 2. Start the backend

```bash
python -m uvicorn shero_backend.api.main:app --app-dir App-Backend/src --host 127.0.0.1 --port 8000 --reload
```

The backend listens on **port 8000**. Set `API_URL=http://127.0.0.1:8000` in the root `.env`; if the port changes, update both `--port` and `API_URL` and restart the services.

Check `http://127.0.0.1:8000/health`; open `http://127.0.0.1:8000/docs` for the
interactive API. Stop the server with Ctrl+C.

### 3. Start the frontend (optional)

In another terminal, activate the same virtual environment and run:

```bash
python -m streamlit run App-Frontend/src/shero_frontend/app.py --server.port 8124
```

Open `http://localhost:8124` for the customer portal. Admin and reviewer login pages are at `http://localhost:8124/admin` and `http://localhost:8124/reviewer`; their dashboards are placeholders.

## API overview

Interactive API docs at `/docs` provide the request schemas. Protected routes
require a bearer access token unless noted otherwise.

### Authentication

Users use `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`,
`POST /auth/logout`, and `GET /auth/me`. Registration assigns the regular
`user` role; callers cannot choose a role. Reviewers use the corresponding
`/auth/reviewer/*` routes; there is no reviewer registration route. Admin
login, refresh, logout, and monitor routes are under `/admin`. The admin account
is initialized from `.env` credentials on first successful admin login.
Passwords are Argon2-hashed and JWTs use HS256.

Demo accounts from `data/knowledge_base/users.csv` are `user1`, `user2`,
`user3`, `reviewer1`, and `reviewer2`; their demo passwords match their
usernames. Admin credentials come from `.env`.

### Chat and conversations

Normal users can start or continue chats with `POST /chat`, list conversations
with `GET /conversations`, read history at
`GET /conversations/{conversation_id}/messages`, and send follow-ups with
`POST /conversations/{conversation_id}/messages`. Responses include
`conversation_id`, `answer`, FAQ `sources`, and `mode` (`supervisor`, `offline`,
). Conversation ownership is
checked against the signed-in user.

### Orders and tickets

Customers use `GET /orders` and `GET /orders/{order_id}` for their own orders.
Tickets are created and listed with `POST /tickets`, `GET /tickets`, and
`GET /tickets/{ticket_id}`. Reviewers use `/reviewer/tickets` routes to claim,
edit, and publish ticket decisions. Admin ticket inspection, assignment,
updates, and audit routes are under `/admin/tickets`; `GET /admin/reviewers` lists active reviewers. Ticket creation uses the shared service to assign the least-busy active reviewer; without one, the ticket remains queued. Reviewers submit their final decision and reply together; the reply is immediately visible to the customer.

See [ARCHITECTURE.md](ARCHITECTURE.md) for every route, ticket states, data flow and current review-graph limitations.

### FAQ index

Initial FAQ ingestion is part of `ingest_all.py`. For an explicit admin refresh,
log in using `POST /admin/login`, then call
`POST /admin/faq-index/reingest` with the bearer token. It reads the configured
`faq.csv` and replaces the Chroma FAQ collection. `POST /admin/faq-index` also
accepts CSV content for an explicit upload/replacement. These admin operations
intentionally reingest even when the collection already has data. Both require
`GOOGLE_API_KEY` for embeddings.

## Data and timestamps

SQLite timestamps are stored as naive UTC. JWT claims and seed CSV timestamps
also use UTC. Databases containing prior IST timestamps must be recreated or
migrated separately because their timezone cannot be inferred from stored
values.

### Admin support analytics

`GET /admin/monitor` requires an admin bearer token and accepts optional
`start_date` and `end_date` (`YYYY-MM-DD`, inclusive UTC). The Analytics page
uses the endpoint to display customer-message intent counts and percentages,
tickets created for human support, the ticket resolution rate, and currently
open tickets. Ticket metrics use the ticket creation date to select the cohort
and each ticket's current status; they are not a historical status snapshot.
Resolution is resolved tickets divided by tickets in recognized open, resolved,
or rejected states, and is not a measure of confirmed customer chat resolution.
Missing intent labels count as `unknown`. The endpoint also retains its original
monitor fields, which are all-time values for backward compatibility.
