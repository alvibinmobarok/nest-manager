"""Accounts, roles and staff management (shared foundation)."""

import uuid

import httpx
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import BadRequest, Conflict, Forbidden, get_or_404
from app.models.user import ROLE_CLASSES, Owner, Tenant, User
from app.schemas.user import StaffCreate, UserAdminUpdate


class UserService:
    def __init__(self, db: Session):
        self.db = db

    # ---- lookups ---------------------------------------------------------------------
    def by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(func.lower(User.email) == email.lower()))

    def list_users(self, actor: User, role: str | None = None, q: str | None = None) -> list[User]:
        if actor.role not in ("owner", "manager"):
            raise Forbidden("Only managers can list users.")
        stmt = select(User).order_by(User.role, User.full_name)
        if role:
            stmt = stmt.where(User.role == role)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(or_(func.lower(User.full_name).like(like), func.lower(User.email).like(like)))
        return list(self.db.scalars(stmt))

    # ---- provisioning ----------------------------------------------------------------
    def provision_from_claims(self, claims: dict) -> User:
        """Create our profile row the first time a Supabase user calls the API."""
        user_id = uuid.UUID(claims["sub"])
        email = (claims.get("email") or "").strip().lower()
        if not email:
            raise BadRequest("Your Supabase account has no email address.")
        existing = self.by_email(email)
        if existing is not None and existing.id != user_id:
            raise Conflict("This email already belongs to another profile. Ask the owner to remove the old profile.")
        meta = claims.get("user_metadata") or {}
        full_name = (meta.get("full_name") or meta.get("name") or email.split("@")[0]).strip()[:120]
        is_bootstrap = settings.bootstrap_owner_email and email == settings.bootstrap_owner_email.strip().lower()
        no_owner_yet = self.db.scalar(select(func.count(User.id)).where(User.role == "owner")) == 0
        cls = Owner if (is_bootstrap and no_owner_yet) else Tenant
        user = cls(id=user_id, email=email, full_name=full_name, phone=meta.get("phone"))
        self.db.add(user)
        self.db.flush()
        return user

    def dev_register(self, email: str, full_name: str, phone: str | None) -> Tenant:
        if self.by_email(email):
            raise Conflict("An account with this email already exists.")
        user = Tenant(email=email.lower(), full_name=full_name.strip(), phone=phone)
        self.db.add(user)
        self.db.flush()
        return user

    def create_staff(self, actor: User, data: StaffCreate) -> User:
        if actor.role == "manager" and data.role == "manager":
            raise Forbidden("Only the owner can create manager accounts.")
        if actor.role not in ("owner", "manager"):
            raise Forbidden("Only managers can create staff accounts.")
        if self.by_email(data.email):
            raise Conflict("An account with this email already exists.")
        user_id = uuid.uuid4()
        if settings.auth_mode == "supabase":
            if not data.password:
                raise BadRequest("A temporary password is required to create the Supabase login.")
            user_id = self._create_supabase_auth_user(data.email, data.password, data.full_name)
        cls = ROLE_CLASSES[data.role]
        user = cls(id=user_id, email=data.email.lower(), full_name=data.full_name, phone=data.phone, work_property_id=data.work_property_id)
        for field in ("employee_code", "specialty", "shift"):
            if hasattr(cls, field) and getattr(data, field) is not None:
                setattr(user, field, getattr(data, field))
        self.db.add(user)
        self.db.flush()
        return user

    def update_user(self, actor: User, user_id: uuid.UUID, data: UserAdminUpdate) -> User:
        user = get_or_404(self.db, User, user_id, "User")
        if actor.role == "manager" and user.role in ("owner", "manager") and user.id != actor.id:
            raise Forbidden("Managers cannot change other managers or the owner.")
        if user.id == actor.id and data.is_active is False:
            raise BadRequest("You cannot deactivate your own account.")
        if data.is_active is not None:
            user.is_active = data.is_active
        if data.phone is not None:
            user.phone = data.phone or None
        if data.clear_work_property:
            user.work_property_id = None
        elif data.work_property_id is not None:
            user.work_property_id = data.work_property_id
        for field in ("employee_code", "specialty", "shift", "organization_name"):
            value = getattr(data, field)
            if value is not None and hasattr(type(user), field):
                setattr(user, field, value)
        self.db.flush()
        return user

    # ---- Supabase Auth admin API ---------------------------------------------------
    @staticmethod
    def _create_supabase_auth_user(email: str, password: str, full_name: str) -> uuid.UUID:
        if not settings.supabase_secret_key:
            raise BadRequest("SUPABASE_SECRET_KEY is not configured on the server.")
        headers = {"apikey": settings.supabase_secret_key}
        if settings.supabase_secret_key.startswith("eyJ"):
            headers["Authorization"] = f"Bearer {settings.supabase_secret_key}"
        r = httpx.post(
            f"{settings.supabase_url}/auth/v1/admin/users",
            json={"email": email, "password": password, "email_confirm": True, "user_metadata": {"full_name": full_name}},
            headers=headers,
            timeout=15,
        )
        if r.status_code in (400, 409, 422):
            raise Conflict(f"Supabase could not create the login: {r.json().get('msg') or r.json().get('message') or r.text}")
        r.raise_for_status()
        return uuid.UUID(r.json()["id"])
