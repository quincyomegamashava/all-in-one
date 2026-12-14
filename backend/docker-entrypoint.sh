#!/bin/sh
set -eu
python - <<'PY'
import os
import time

from sqlalchemy import create_engine, text

url = os.environ["DATABASE_URL"]
last = None
for _ in range(30):
    try:
        engine = create_engine(url)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        break
    except Exception as exc:
        last = exc
        time.sleep(1)
else:
    raise SystemExit(f"database not ready: {last}")
PY
alembic upgrade head
python -m app.cli seed
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
