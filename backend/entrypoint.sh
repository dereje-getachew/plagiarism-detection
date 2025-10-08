#!/bin/sh
set -e

RETRIES=${RETRIES:-30}
SLEEP=${SLEEP:-2}

echo ">> Waiting for Postgres to be reachable..."

i=0
while [ $i -lt $RETRIES ]; do
  if python - <<PY >/dev/null 2>&1
import os, sys
try:
    import psycopg2
    from urllib.parse import urlparse
    url = os.getenv("DATABASE_URL")
    if not url:
        sys.exit(1)
    p = urlparse(url)
    conn = psycopg2.connect(host=p.hostname, port=p.port, dbname=p.path.lstrip('/'), user=p.username, password=p.password, connect_timeout=2)
    conn.close()
    sys.exit(0)
except Exception:
    sys.exit(2)
PY
  then
    echo "Postgres reachable"
    break
  fi
  i=$((i+1))
  echo "Postgres not ready — sleeping $SLEEP (attempt $i/$RETRIES)..."
  sleep $SLEEP
done

if [ $i -ge $RETRIES ]; then
  echo "Postgres unreachable after $RETRIES attempts"
  exit 1
fi

echo ">> Waiting for Redis to be reachable..."
i=0
while [ $i -lt $RETRIES ]; do
  if python - <<PY >/dev/null 2>&1
import os, sys
try:
    import redis
    h=os.getenv('REDIS_HOST','redis')
    p=int(os.getenv('REDIS_PORT','6379'))
    r=redis.Redis(host=h, port=p, socket_connect_timeout=2)
    r.ping()
    sys.exit(0)
except Exception:
    sys.exit(2)
PY
  then
    echo "Redis reachable"
    break
  fi
  i=$((i+1))
  echo "Redis not ready — sleeping $SLEEP (attempt $i/$RETRIES)..."
  sleep $SLEEP
done

if [ $i -ge $RETRIES ]; then
  echo "Redis unreachable after $RETRIES attempts"
  exit 1
fi

echo ">> Running Alembic migrations..."
alembic upgrade head

echo ">> Starting Gunicorn (Uvicorn workers)..."
exec gunicorn -k uvicorn.workers.UvicornWorker \
    -w ${WEB_CONCURRENCY:-4} \
    --threads ${GUNICORN_THREADS:-4} \
    --bind 0.0.0.0:8000 \
    app.main:app
