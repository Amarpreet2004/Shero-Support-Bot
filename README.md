# Shero Support Bot

This repository contains a FastAPI customer-support backend and the Streamlit frontend in `App-Frontend`. The backend supports authentication, FAQ chat, conversations, tickets and reviewer/admin workflows. See the [backend README](App-Backend/README.md) for API details.

> **Frontend status:** The customer portal supports login, chat and ticket tracking. Admin and reviewer login pages exist, but their dashboards are placeholders; open `/admin` or `/reviewer` directly. See the [frontend README](App-Frontend/README.md).

## Prerequisites

Python 3.11 or later and pip are required. Run commands from the repository root. Use separate terminals for the backend and Streamlit. A Google API key is needed for the LLM supervisor and to create FAQ embeddings; the model-free fallback is used when the model is unavailable.

## 1. Install and configure

### Windows PowerShell

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
~~~

### Bash (Linux/macOS)

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
[ -f .env ] || cp .env.example .env
~~~

Edit the root `.env`:

- `JWT_SECRET_KEY`: set a unique random value of at least 32 characters; do not use the example value.
- `ADMIN_USERNAME` and `ADMIN_PASSWORD`: set your admin credentials.
- `GOOGLE_API_KEY`: set a valid key for FAQ embeddings and semantic retrieval.
- `SUPPORT_LLM_MODEL`: optional model setting.
- `COOKIE_SECRET_KEY`: set a stable secret to enable encrypted refresh-cookie persistence in the frontend.
- `API_URL`: optional Streamlit backend URL; defaults to `http://127.0.0.1:8000`.

The copy commands preserve an existing `.env`. Restart the backend after changing its environment settings.

## 2. Prepare the database


For a fresh setup with Gemini embedding access, load the synthetic SQLite data and FAQ CSV into Chroma. Existing relational IDs are left unchanged, and a populated FAQ collection is skipped:

~~~bash
python App-Backend/scripts/ingest_all.py
~~~

For a fresh setup without embedding API access, seed SQLite without building the FAQ vector index:

~~~bash
python App-Backend/scripts/ingest_all.py --skip-faq-index
~~~

The flag does not remove an existing Chroma index. Keyword search uses the local index when available and otherwise reads the FAQ CSV. Run normal ingestion later to build an empty index when embedding access is available.

Demo users are `user1`, `user2`, `user3`, `reviewer1` and `reviewer2`; their demo passwords match their usernames. Ingestion inserts missing IDs rather than replacing existing records. The SQLite database is `App-Backend/data/shero_support.db`; FAQ vectors are stored in `App-Backend/data/faq_index`.

To start with a clean database, **stop all backend processes first**. The following commands delete the application database, including accounts and sessions, then reload seed data:

~~~bash
python App-Backend/scripts/reset_all.py
python App-Backend/scripts/ingest_all.py
~~~

The app creates missing tables on startup but does **not** update the structure of existing tables. If your database predates the current schema, reset and re-ingest it; use `--skip-faq-index` on the ingestion command if embedding access is unavailable. Reset deletes the SQLite database and its data, but does not remove the Chroma FAQ store. Database timestamps are stored as naive UTC. Existing databases containing IST values must be recreated or migrated separately before using this version. The admin FAQ upload endpoint can explicitly replace the FAQ collection; generating embeddings requires a Gemini API key.

## 3. Start the backend

In the first activated terminal, use the same command in PowerShell or Bash:

~~~bash
python -m uvicorn shero_backend.api.main:app --app-dir App-Backend/src --host 127.0.0.1 --port 8000 --reload
~~~

The backend runs on **port 8000**. Keep `API_URL=http://127.0.0.1:8000` in the root `.env`; if you choose another backend port, update both `--port` and `API_URL` and restart the services.

Open `http://127.0.0.1:8000/health` for a health check or `http://127.0.0.1:8000/docs` for interactive API documentation. Stop the server with Ctrl+C.

## 4. Refresh the FAQ index (optional)

The initial FAQ ingestion already runs as part of `ingest_all.py` in step 2. To explicitly rebuild it later, log in using `POST /admin/login` in the API docs and call `POST /admin/faq-index/reingest` with the returned bearer token. This reads the configured `faq.csv` and replaces the Chroma collection. See the [backend README](App-Backend/README.md#faq-index) for details.

## 5. Start Streamlit

Open a second terminal at the repository root and activate the same environment.

### Windows PowerShell

~~~powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run App-Frontend/src/shero_frontend/app.py --server.port 8124
~~~

### Bash (Linux/macOS)

~~~bash
source .venv/bin/activate
python -m streamlit run App-Frontend/src/shero_frontend/app.py --server.port 8124
~~~

Open `http://localhost:8124` for the customer portal, `http://localhost:8124/admin` for admin login, or `http://localhost:8124/reviewer` for reviewer login. Those two dashboards are currently placeholders. Stop Streamlit with Ctrl+C.

## Tests

In an activated environment, install pytest with `python -m pip install pytest`, then run `python -m pytest App-Backend/tests App-Frontend/tests`. Some tests may need additional configuration or external services; see the individual test files.
