# Streamlit frontend

This is the existing Streamlit interface. It uses the repository's root Python environment and sends HTTP requests to `API_URL` (default `http://127.0.0.1:8000`). It does not have its own database.

## Current backend compatibility

**This frontend is not currently compatible with the Shero support backend.** Its claims-oriented API client uses endpoints such as `/threads`, `/knowledge/query`, `/claims`, `/reviews` and `/evaluation`. The current backend instead exposes `/chat`, `/conversations`, `/tickets`, reviewer endpoints and bearer-token authentication. The `/health` check may work, but a green health indicator does not mean chat or other workflows will work. Connecting them requires frontend changes; these instructions do not make those changes.

## Setup

From the repository root, install Python 3.11 or later and create an environment. These commands install `httpx` and `scikit-learn` explicitly because the project uses them without listing them as direct runtime dependencies.

### Windows PowerShell

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e . httpx scikit-learn
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
~~~

### Bash (Linux/macOS)

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e . httpx scikit-learn
[ -f .env ] || cp .env.example .env
~~~

Set `API_URL` in the root `.env` if the backend is not at `http://127.0.0.1:8000`. The frontend also reads `TOP_K`, default `5`. Backend configuration and startup are in the [project README](../README.md).

## Run

Start the backend as described in the [project README](../README.md#3-start-the-backend). In a second terminal at the repository root:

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

Open `http://localhost:8124` and press Ctrl+C to stop Streamlit. The compatibility limitation above still applies.

## Tests

In either activated shell, install pytest with `python -m pip install pytest`, then run:

~~~bash
python -m pytest App-Frontend/tests
~~~

The existing [architecture document](ARCHITECTURE.md) describes the older claims-oriented frontend, not a working integration with the current backend.
