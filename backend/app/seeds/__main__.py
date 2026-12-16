"""python -m app.seeds [--reset]"""

import sys

from sqlalchemy import func, select

import app.main  # noqa: F401  (loads models, services, subscriptions, providers)
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
from app.models.user import User
from app.seeds import run_all


def main() -> None:
    reset = "--reset" in sys.argv
    if reset:
        if settings.environment == "production":
            sys.exit("Refusing to reset a production database.")
        print("Dropping all tables...")
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.scalar(select(func.count(User.id))):
            sys.exit("The database already has users. Use --reset to start over (development only).")
        print("Seeding demo data...")
        run_all(db)
        print("Done. Demo logins: owner@nestdemo.com, manager@nestdemo.com, tanvir@nestdemo.com, "
              "plumber@nestdemo.com, gate@nestdemo.com (dev mode: pick them on the login page).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
