"""Controller: list and trigger scheduled jobs (Owner, or an external cron with the secret)."""

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.scheduler import get_job, list_jobs, run_job

router = APIRouter(prefix="/api/jobs", tags=["jobs"])
bearer = HTTPBearer(auto_error=False)


def _cron_ok(secret: str | None) -> bool:
    return secret is not None and hmac.compare_digest(secret, settings.cron_secret)


def _require_owner(credentials: HTTPAuthorizationCredentials | None, db: Session) -> None:
    # Imported here so the scheduler works (with the cron secret) before accounts exist.
    try:
        from app.core.security import get_current_user
    except ModuleNotFoundError as exc:
        if exc.name != "app.core.security":
            raise
        raise HTTPException(401, "Send the X-Cron-Secret header to run jobs.") from None

    user = get_current_user(credentials, db)
    if user.role != "owner":
        raise HTTPException(403, "Only the owner can run jobs.")


def owner_or_cron(
    x_cron_secret: str | None = Header(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> None:
    if not _cron_ok(x_cron_secret):
        _require_owner(credentials, db)


@router.get("", dependencies=[Depends(owner_or_cron)])
def jobs():
    return [{"name": j.name, "description": j.description, "schedule": j.trigger} for j in list_jobs()]


@router.post("/{name}/run")
def run(
    name: str,
    x_cron_secret: str | None = Header(default=None),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
):
    if get_job(name) is None:
        raise HTTPException(404, "Unknown job.")
    if not _cron_ok(x_cron_secret):
        _require_owner(credentials, db)
    db.close()  # the job opens its own session
    return {"job": name, "result": run_job(name)}
