# Backend quick start

From the repository root, run:

```powershell
python -m pip install -e .
uvicorn shero_backend.api.main:app --app-dir App-Backend/src --reload
```

The API creates the database table at startup and exposes `GET /health`,
`GET /orders`, and `GET /orders/{order_id}`. An unknown order returns 404.

## Support database scripts

From the repository root, use the transactional ingestion script:

```powershell
python App-Backend/data/scripts/ingest_all.py
```

To delete that database, stop all processes using it and run:

```powershell
python App-Backend/data/scripts/reset_all.py
```

These scripts target `App-Backend/data/shero_support.db`. The current API uses
the separate legacy `App-Backend/data/orders.db`; the reset script does not
remove it, and ingestion does not populate it. The alternative scripts in
`App-Backend/scripts` are retained for compatibility; their ingestion commits
each table separately rather than using one transaction.

FAQ services read the repository-root `.env` file. An active FAQ index must be
built and activated before retrieval; generating embeddings requires a Gemini
API key.
