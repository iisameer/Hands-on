# NetPulse - Hands-on 6

This separate project extends Hands-on 5 with React device registration, search, status filtering, and device-type filtering. It preserves the H5 FastAPI API, SQLite data, seed script, structured logs, request IDs, summary cards, and inventory dashboard. No pagination UI or status editing is added.

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8005
```

Open http://127.0.0.1:8004/docs for Swagger UI.

In a second terminal:

```bash
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL printed in the terminal. The development proxy forwards `/api` requests to the H6 FastAPI server on port 8005.

## Verify

```bash
python -m pytest -q
python scripts/seed_devices.py
```

The dashboard Add Device form uses the actual POST schema: `device_id`, `name`, `device_type`, `ip_address`, and optional `status` (defaults online). The H5 seed script remains repeatable. Search and selected status/type filters are sent to the existing `GET /devices` endpoint; the summary cards continue to count the full inventory. The API's limit/offset behavior remains available, but this level adds no pagination controls.

## Architecture

- `app/logging_config.py`: configures standard logging and structlog JSON rendering once, with a final-field redaction processor.
- `app/main.py`: binds and returns request IDs, logs request completion, and reports handled/unhandled errors.
- `app/routes`, `app/services`, and `app/events.py`: emit registration, status-change, and offline-alert events using the request context; IDs are not passed as function arguments.
- `app/db` and `app/repositories`: retain the Hands-on 3 SQLite persistence and transaction boundary.
- `scripts/seed_devices.py`: inserts the handout's 15 demo devices without overwriting existing records.
- `frontend`: typed React/Vite dashboard with API-backed registration, search, status/type filters, loading, error, and empty states.

Logs include `event`, `level`, `timestamp`, and, for HTTP events, `request_id`. INFO records describe successful operations, WARNING records describe handled 404/409 domain errors, and ERROR records include unexpected exception type and traceback. Do not log request bodies, credentials, or personal data. Exact top-level fields named `password`, `token`, `api_key`, `authorization`, or `secret` are masked as a last-resort safety net; nested values and arbitrary sensitive fields are not automatically detected.

Uvicorn is the ASGI server and FastAPI is the ASGI application. ASGI supports async endpoints such as the simulated probe, unlike the older synchronous WSGI interface. The probe endpoint performs a short synchronous SQLAlchemy lookup in its async handler for this beginner lab; production code should use async SQLAlchemy or carefully offload database access.

The API's `netpulse.db` persists across Uvicorn restarts. Tests override the same `get_session` dependency with a temporary SQLite file and never modify this application database. The frontend's form validates required fields and IPv4 input before sending the same request schema used by Swagger.