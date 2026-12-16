"""Apply the SQL files in ../supabase (RLS, storage buckets, Realtime) to DATABASE_URL.

    python -m app.supabase_setup

Run it after the backend has created the tables, and again whenever a teammate adds a
module (every file is idempotent). The same files can be pasted into the Supabase SQL Editor.
"""

import sys
from pathlib import Path

from app.core.config import settings
from app.core.database import engine

SQL_DIR = Path(__file__).resolve().parents[2] / "supabase"


def apply(target_engine=engine) -> list[str]:
    files = sorted(SQL_DIR.glob("*.sql"))
    if not files:
        raise FileNotFoundError(f"No .sql files found in {SQL_DIR}")
    for path in files:
        with target_engine.begin() as conn:
            # raw driver cursor without parameters: the SQL is sent as-is (it contains % and $$)
            with conn.connection.dbapi_connection.cursor() as cur:
                cur.execute(path.read_text(encoding="utf-8"))
    return [p.name for p in files]


def main() -> None:
    if not settings.is_postgres:
        sys.exit("DATABASE_URL must point to your Supabase PostgreSQL database.")
    for name in apply():
        print(f"applied {name}")


if __name__ == "__main__":
    main()
