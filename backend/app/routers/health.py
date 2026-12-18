"""Controller: health check (used by hosting platforms and the frontend banner)."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import registry
from app.core.config import settings
from app.core.database import get_db
from app.core.scheduler import list_jobs

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("select 1"))
    from app.main import loaded_routers

    return {
        "status": "ok",
        "database": "postgresql" if settings.is_postgres else "sqlite",
        "auth_mode": settings.auth_mode,
        "modules": loaded_routers,
        "jobs": [j.name for j in list_jobs()],
        "extensions": registry.describe(),
    }
