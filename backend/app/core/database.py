"""Database engine, session factory and the declarative Base for all models.

Locally the project can run on SQLite with no setup. With the team's Supabase project it
connects to Supabase PostgreSQL through SQLAlchemy (the faculty-approved setup).
"""

from collections.abc import Callable, Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings


class Base(DeclarativeBase):
    """Every model in app/models inherits from this class."""


def _make_engine(url: str):
    kwargs: dict = {"future": True}
    if url.startswith("sqlite"):
        # timeout: a request waits up to 30 s for another one's write instead of failing.
        kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kwargs["poolclass"] = StaticPool
    else:
        kwargs["pool_pre_ping"] = True
        kwargs["pool_size"] = 5
        kwargs["max_overflow"] = 5
        if ":6543" in url:
            # Supabase transaction pooler does not support prepared statements.
            kwargs["connect_args"] = {"prepare_threshold": None}
    eng = create_engine(url, **kwargs)

    if url.startswith("sqlite"):
        # Recipe from the SQLAlchemy docs: lets SQLite use SAVEPOINTs and enforce FKs.
        # BEGIN IMMEDIATE takes SQLite's write lock at the start of each transaction, so two
        # requests at once (React runs effects twice in development) queue up instead of
        # failing with "database is locked". PostgreSQL is not affected.
        @event.listens_for(eng, "connect")
        def _on_connect(dbapi_connection, _record):
            dbapi_connection.isolation_level = None
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        @event.listens_for(eng, "begin")
        def _on_begin(conn):
            conn.exec_driver_sql("BEGIN IMMEDIATE")

    return eng


engine = _make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---- "after commit" callbacks ---------------------------------------------------------
# Side effects that must only happen once data is really saved (for example telling the
# browsers that a bed became free) are queued with on_commit() and run after COMMIT.

def on_commit(db: Session, callback: Callable[[], None]) -> None:
    db.info.setdefault("after_commit", []).append(callback)


@event.listens_for(Session, "after_commit")
def _run_after_commit(session: Session) -> None:
    callbacks = session.info.pop("after_commit", [])
    for cb in callbacks:
        try:
            cb()
        except Exception:  # noqa: BLE001 - a failed side effect must not break the request
            import logging

            logging.getLogger("nestmanager").exception("after-commit callback failed")


@event.listens_for(Session, "after_soft_rollback")
def _clear_after_rollback(session: Session, previous_transaction) -> None:
    # Only a rollback of the outermost transaction cancels queued side effects;
    # a rolled-back SAVEPOINT (e.g. a failed event handler) must not.
    if previous_transaction.parent is None and not previous_transaction.nested:
        session.info.pop("after_commit", None)
        session.info.pop("realtime_queue", None)
