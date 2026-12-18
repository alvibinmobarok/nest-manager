"""Demo data for development and the viva.

    python -m app.seeds            # fill an empty database
    python -m app.seeds --reset    # drop all tables first (never in production)

Every file in this folder has ORDER and run(db, ctx). Files run in ORDER, so each team
member's demo data lives next to their feature and is added when their files are added.
In Supabase mode the demo logins are created in Supabase Auth with SEED_PASSWORD.
"""

import importlib
import pkgutil
from typing import Any

from sqlalchemy.orm import Session


def seed_modules() -> list[Any]:
    mods = [importlib.import_module(f"{__name__}.{m.name}") for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_")]
    return sorted((m for m in mods if hasattr(m, "run")), key=lambda m: getattr(m, "ORDER", 100))


def run_all(db: Session) -> dict[str, Any]:
    from app.core import timeutils

    ctx: dict[str, Any] = {}
    try:
        for mod in seed_modules():
            mod.run(db, ctx)
            db.commit()
            timeutils.set_fake_now(None)
            print(f"  seeded: {mod.__name__.rsplit('.', 1)[-1]}")
    finally:
        timeutils.set_fake_now(None)
    return ctx
