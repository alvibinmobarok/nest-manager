"""FastAPI application entry point.

Run locally:  uvicorn app.main:app --reload   (from the backend folder)

Feature modules plug themselves in automatically:
* every file in app/models is imported (tables are known to SQLAlchemy),
* every file in app/services is imported (event subscriptions, jobs, billing providers),
* every file in app/routers that defines `router` is included.
So each team member adds their own files without editing this file.
"""

import importlib
import logging
import pkgutil
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app import models as _models  # noqa: F401  (imports every model module)
from app import routers as routers_pkg
from app import services as services_pkg
from app.core.config import settings
from app.core.database import Base, engine
from app.core.errors import DomainError, domain_error_handler
from app.core.scheduler import shutdown_scheduler, start_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("nestmanager")

# Import every service module so their @subscribe / @scheduled_job / providers register.
for _m in pkgutil.iter_modules(services_pkg.__path__):
    importlib.import_module(f"app.services.{_m.name}")


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


def lockdown_supabase_tables() -> None:
    """Enable RLS on every table in the public schema (PostgreSQL only).

    Supabase exposes public tables through its REST API using the public key that ships
    in the frontend. With RLS on and no policy, that key can read or write nothing.
    FastAPI connects as the database owner, which RLS does not restrict.
    """
    if not (settings.is_postgres and settings.supabase_lockdown):
        return
    with engine.begin() as conn:
        tables = conn.execute(text("select tablename from pg_tables where schemaname = 'public'")).scalars().all()
        for table in tables:
            conn.execute(text(f'alter table public."{table}" enable row level security'))
    log.info("Row Level Security enabled on %d public tables", len(tables))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.auto_create_tables:
        create_tables()
    lockdown_supabase_tables()
    start_scheduler()
    yield
    shutdown_scheduler()


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)
app.add_exception_handler(DomainError, domain_error_handler)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

loaded_routers: list[str] = []
for _m in sorted(pkgutil.iter_modules(routers_pkg.__path__), key=lambda m: m.name):
    module = importlib.import_module(f"app.routers.{_m.name}")
    if hasattr(module, "router"):
        app.include_router(module.router)
        loaded_routers.append(_m.name)


@app.get("/", include_in_schema=False)
def root():
    return {"app": settings.app_name, "docs": "/docs", "health": "/api/health"}
