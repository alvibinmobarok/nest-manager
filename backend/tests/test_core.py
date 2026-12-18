"""Foundation, backend core (Md Ashfaqul Awal): app start, health, events, scheduled jobs."""



from app.core import events
from app.core.config import settings


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and "health" in body["modules"]


def test_jobs_run_with_the_cron_secret(client):
    from app.core.scheduler import scheduled_job

    @scheduled_job("test.ping", "Answers pong", minute=0)
    def ping(_db):
        return {"pong": True}

    assert client.post("/api/jobs/no.such.job/run", headers={"X-Cron-Secret": settings.cron_secret}).status_code == 404
    assert client.post("/api/jobs/test.ping/run", headers={"X-Cron-Secret": "wrong"}).status_code == 401
    r = client.post("/api/jobs/test.ping/run", headers={"X-Cron-Secret": settings.cron_secret})
    assert r.status_code == 200 and r.json()["result"] == {"pong": True}
    assert any(j["name"] == "test.ping" for j in client.get("/api/jobs", headers={"X-Cron-Secret": settings.cron_secret}).json())
    from app.core import scheduler

    scheduler._jobs.pop("test.ping", None)


def test_event_handler_failure_does_not_break_caller(db):
    seen = []

    @events.subscribe("test.event")
    def ok(_db, ev):
        seen.append(ev.get("x"))

    @events.subscribe("test.event")
    def boom(_db, _ev):
        raise RuntimeError("handler bug")

    events.publish(db, "test.event", x=1)
    assert seen == [1]


def test_local_sqlite_file_queues_simultaneous_writes(tmp_path):
    """Two requests writing at once (React runs effects twice in development) must not fail
    with "database is locked" on the local SQLite file."""
    import threading
    import time

    from sqlalchemy import Column, Integer, MetaData, Table, select, update

    from app.core.database import _make_engine

    eng = _make_engine(f"sqlite:///{tmp_path / 'race.db'}")
    meta = MetaData()
    counter = Table("counter", meta, Column("id", Integer, primary_key=True), Column("n", Integer))
    meta.create_all(eng)
    with eng.begin() as conn:
        conn.execute(counter.insert().values(id=1, n=0))
    errors = []

    def bump():
        try:
            with eng.begin() as conn:
                n = conn.execute(select(counter.c.n)).scalar_one()
                time.sleep(0.02)
                conn.execute(update(counter).values(n=n + 1))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=bump) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    with eng.connect() as conn:
        assert conn.execute(select(counter.c.n)).scalar_one() == 8
    eng.dispose()
    assert not errors
