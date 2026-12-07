#!/bin/sh
# Single-container start: Next.js on a private port, the API on the public $PORT in front of it.
set -e
PORT="${PORT:-8000}"
export WEB_UPSTREAM="${WEB_UPSTREAM:-http://127.0.0.1:3000}"
(cd /app/apps/web && HOSTNAME=127.0.0.1 PORT=3000 node_modules/.bin/next start -H 127.0.0.1 -p 3000) &
uv run alembic upgrade head
exec uv run --directory apps/api uvicorn somewhere_api.main:app --host 0.0.0.0 --port "$PORT" --proxy-headers --forwarded-allow-ips='*'
