#!/bin/sh
# Container start-up: wait for the database, migrate, optionally seed, then run the given command.
set -e

echo "⏳ Waiting for database…"
python - <<'PY'
import asyncio, sys
from sqlalchemy import text
from app.core.database import engine

async def wait():
    for attempt in range(30):
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return
        except Exception as exc:  # noqa: BLE001
            print(f"  database not ready ({exc.__class__.__name__}), retrying…")
            await asyncio.sleep(2)
    sys.exit("Database never became available")

asyncio.run(wait())
PY

echo "📦 Applying migrations…"
alembic upgrade head

if [ "${SEED_DEMO_DATA:-true}" = "true" ]; then
  echo "🌱 Seeding demo data (skipped if already present)…"
  python -m scripts.seed
fi

exec "$@"
