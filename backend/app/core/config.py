"""Application settings.

Values come from environment variables or from backend/.env (copy .env.example).
Never commit a real .env file: it holds database passwords and secret keys.
"""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    app_name: str = "NestManager API"

    # ---- Database -----------------------------------------------------------------
    # Local default is a SQLite file so the project runs with zero setup.
    # Team / production value: the Supabase Session pooler connection string, e.g.
    # postgresql+psycopg://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
    database_url: str = "sqlite:///./nestmanager.db"
    auto_create_tables: bool = True
    # On PostgreSQL, enable Row Level Security on every public table at startup so the
    # public Supabase key can never read or write tables directly (FastAPI is unaffected).
    supabase_lockdown: bool = True

    # ---- Web -----------------------------------------------------------------------
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    frontend_url: str = "http://localhost:5173"
    public_api_url: str = "http://localhost:8000"
    app_timezone: str = "Asia/Dhaka"
    currency: str = "bdt"

    # ---- Authentication --------------------------------------------------------------
    # "supabase": verify Supabase Auth access tokens (the faculty-approved setup).
    # "dev": FastAPI issues its own tokens for seeded demo users. Refused in production.
    auth_mode: Literal["dev", "supabase"] = "dev"
    dev_jwt_secret: str = "dev-only-secret-change-me-dev-only-secret"
    bootstrap_owner_email: str = ""  # first login with this email becomes the Owner
    seed_password: str = "NestManager#2026"  # password of demo logins created by `python -m app.seeds` (Supabase mode)
    supabase_url: str = ""  # https://<project-ref>.supabase.co
    supabase_secret_key: str = ""  # sb_secret_... (or legacy service_role key). Server only!
    supabase_jwt_secret: str = ""  # only for older projects that still sign tokens with HS256

    # ---- File storage --------------------------------------------------------------
    storage_backend: Literal["local", "supabase"] = "local"
    local_storage_dir: str = "./storage_local"
    max_upload_mb: int = 5

    # ---- Payments (test mode only) -------------------------------------------------
    payment_gateway: Literal["mock", "stripe"] = "mock"
    stripe_secret_key: str = ""  # sk_test_...
    stripe_webhook_secret: str = ""  # whsec_...

    # ---- Scheduled jobs --------------------------------------------------------------
    enable_scheduler: bool = True
    cron_secret: str = "change-me-cron-secret"

    # ---- Business rules ------------------------------------------------------------
    invoice_due_day: int = 10
    deposit_months: int = 2
    min_stay_days: int = 30
    booking_confirm_days: int = 3
    waitlist_offer_hours: int = 48
    tour_min_notice_minutes: int = 30  # how far ahead a video tour must be booked
    complaint_escalation_days: int = 3
    contract_reminder_days: str = "30,7"
    default_violation_fine: float = 500.0
    warnings_before_fine: int = 2

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def reminder_days(self) -> list[int]:
        return sorted({int(x) for x in self.contract_reminder_days.split(",") if x.strip()}, reverse=True)

    @property
    def signaling_mode(self) -> str:
        """How the browser exchanges WebRTC signals for virtual tours."""
        return "supabase" if self.auth_mode == "supabase" else "dev"

    @model_validator(mode="after")
    def _check(self) -> "Settings":
        if self.environment == "production":
            if self.auth_mode == "dev":
                raise ValueError("AUTH_MODE=dev is not allowed in production. Use AUTH_MODE=supabase.")
            if self.cron_secret == "change-me-cron-secret":
                raise ValueError("Set CRON_SECRET to a long random value in production.")
        if self.auth_mode == "supabase" and not self.supabase_url:
            raise ValueError("AUTH_MODE=supabase needs SUPABASE_URL.")
        if self.storage_backend == "supabase" and not (self.supabase_url and self.supabase_secret_key):
            raise ValueError("STORAGE_BACKEND=supabase needs SUPABASE_URL and SUPABASE_SECRET_KEY.")
        if self.payment_gateway == "stripe":
            if not self.stripe_secret_key.startswith("sk_test_"):
                raise ValueError("Only Stripe TEST keys (sk_test_...) are allowed in this project.")
            if not self.stripe_webhook_secret:
                raise ValueError("PAYMENT_GATEWAY=stripe needs STRIPE_WEBHOOK_SECRET.")
        self.supabase_url = self.supabase_url.rstrip("/")
        self.public_api_url = self.public_api_url.rstrip("/")
        self.frontend_url = self.frontend_url.rstrip("/")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
