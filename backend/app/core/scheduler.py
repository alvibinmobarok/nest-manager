"""Scheduled jobs (APScheduler).

Modules declare jobs with @scheduled_job. When the API runs, APScheduler fires them on
time. Every job is also reachable at POST /api/jobs/{name}/run:
  * the Owner can press "Run now" in the web app (handy for demos), and
  * an external cron (e.g. a scheduled GitHub Action) can call it with the X-Cron-Secret
    header. Use that when the backend is hosted on a free plan that sleeps, because a
    sleeping server cannot run in-process timers.
Every job must be safe to run twice (idempotent).
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings

log = logging.getLogger("nestmanager.scheduler")

JobFunc = Callable[[Session], dict[str, Any] | None]


@dataclass
class Job:
    name: str
    func: JobFunc
    description: str
    trigger: dict[str, Any] = field(default_factory=dict)  # APScheduler cron or interval args


_jobs: dict[str, Job] = {}
_scheduler = None


def scheduled_job(name: str, description: str, **trigger: Any) -> Callable[[JobFunc], JobFunc]:
    """Register a job. trigger: cron fields (hour=1, minute=0, day=1) or interval (hours=1)."""

    def decorator(fn: JobFunc) -> JobFunc:
        _jobs[name] = Job(name=name, func=fn, description=description, trigger=trigger)
        return fn

    return decorator


def list_jobs() -> list[Job]:
    return [ _jobs[k] for k in sorted(_jobs) ]


def get_job(name: str) -> Job | None:
    return _jobs.get(name)


def run_job(name: str) -> dict[str, Any]:
    """Run one job in its own session and commit. Returns the job's summary."""
    from app.core.database import SessionLocal

    job = _jobs[name]
    db = SessionLocal()
    try:
        result = job.func(db) or {}
        db.commit()
        log.info("Job %s finished: %s", name, result)
        return result
    except Exception:
        db.rollback()
        log.exception("Job %s failed", name)
        raise
    finally:
        db.close()


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None or not settings.enable_scheduler:
        return
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    from apscheduler.triggers.interval import IntervalTrigger

    sched = BackgroundScheduler(timezone=settings.app_timezone)
    for job in _jobs.values():
        trig = dict(job.trigger)
        if any(k in trig for k in ("hours", "minutes", "seconds")):
            trigger = IntervalTrigger(**trig)
        else:
            trigger = CronTrigger(**trig)

        def _runner(n: str = job.name) -> None:
            try:
                run_job(n)
            except Exception:  # noqa: BLE001 - already logged
                pass

        sched.add_job(_runner, trigger, id=job.name, replace_existing=True, coalesce=True, max_instances=1)
    sched.start()
    _scheduler = sched
    log.info("Scheduler started with %d jobs", len(_jobs))


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
