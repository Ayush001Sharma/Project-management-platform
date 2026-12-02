#!/bin/sh
# Container entrypoint: wait for the database, apply migrations, start the API.
# Any failure stops the container with a clear message (set -e + explicit checks).
set -eu

DB_WAIT_TIMEOUT="${DB_WAIT_TIMEOUT:-60}"

echo "[entrypoint] Waiting up to ${DB_WAIT_TIMEOUT}s for the database..."
if ! python -m app.database.wait_for_db --timeout "${DB_WAIT_TIMEOUT}"; then
    echo "[entrypoint] ERROR: the database is not reachable. Check DATABASE_URL and that the db service is healthy. Not starting the API." >&2
    exit 1
fi

echo "[entrypoint] Applying database migrations (alembic upgrade head)..."
if ! alembic upgrade head; then
    echo "[entrypoint] ERROR: database migration failed (see the error above). Not starting the API." >&2
    exit 1
fi

echo "[entrypoint] Migrations applied. Starting the API on 0.0.0.0:8000..."
# --proxy-headers: the frontend's nginx forwards requests; trust it inside the compose network.
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips="*"
