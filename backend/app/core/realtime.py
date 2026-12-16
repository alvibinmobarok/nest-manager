"""Server-side Supabase Realtime broadcasts.

Chat messages and notifications reach browsers through Supabase Realtime "Postgres
Changes" (the browser subscribes to new rows, filtered by RLS). Some live updates carry
no private data, such as "a bed in room X just became free". FastAPI sends those as
Broadcast messages through the Realtime REST API after the database COMMIT.

In local dev mode (no Supabase) this is a no-op and the pages poll FastAPI instead.
"""

import logging
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import on_commit

log = logging.getLogger("nestmanager.realtime")


def realtime_enabled() -> bool:
    return bool(settings.supabase_url and settings.supabase_secret_key)


def _send(messages: list[dict[str, Any]]) -> None:
    headers = {"apikey": settings.supabase_secret_key, "Content-Type": "application/json"}
    if settings.supabase_secret_key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {settings.supabase_secret_key}"
    try:
        httpx.post(
            f"{settings.supabase_url}/realtime/v1/api/broadcast",
            json={"messages": messages},
            headers=headers,
            timeout=5,
        )
    except httpx.HTTPError:
        log.warning("Realtime broadcast failed", exc_info=True)


def broadcast(db: Session, topic: str, event: str, payload: dict[str, Any] | None = None) -> None:
    """Queue a public broadcast; it is sent only if the transaction commits."""
    if not realtime_enabled():
        return
    queued = db.info.setdefault("realtime_queue", [])
    if not queued:
        on_commit(db, lambda: _send(db.info.pop("realtime_queue", [])))
    queued.append({"topic": topic, "event": event, "payload": payload or {}, "private": False})
