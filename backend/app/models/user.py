"""User and its five roles (class diagram package 01: Identity and Property).

Single-table inheritance: one `users` table, and the `role` column decides which Python
class a row becomes (Owner, Manager, Tenant, MaintenanceStaff or Gatekeeper). This
mirrors the class diagram, where all five roles extend User.

With Supabase Auth, users.id is the same UUID as auth.users.id. Logins and passwords
live in Supabase; roles and profile data live here, controlled only by FastAPI.
"""

import uuid
from datetime import date

from sqlalchemy import Boolean, Date, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.base import Timestamped, UUIDPk

ROLES = ("owner", "manager", "tenant", "maintenance_staff", "gatekeeper")
STAFF_ROLES = ("manager", "maintenance_staff", "gatekeeper")
MANAGER_ROLES = ("owner", "manager")


class User(UUIDPk, Timestamped, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(30))
    role: Mapped[str] = mapped_column(String(30), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Workplace of maintenance staff and gatekeepers (no FK so this table has no
    # dependency on the property module).
    work_property_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, index=True)

    __mapper_args__ = {"polymorphic_on": "role", "polymorphic_abstract": True}

    def update_contact(self, phone: str | None = None, full_name: str | None = None) -> None:
        if phone is not None:
            self.phone = phone.strip() or None
        if full_name is not None and full_name.strip():
            self.full_name = full_name.strip()

    def get_role(self) -> str:
        return self.role

    @property
    def is_manager_like(self) -> bool:
        return self.role in MANAGER_ROLES

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.email}>"


class Owner(User):
    organization_name: Mapped[str | None] = mapped_column(String(150))
    __mapper_args__ = {"polymorphic_identity": "owner"}

    def assign_manager(self, property_obj, manager: "Manager | None") -> None:
        property_obj.manager_id = manager.id if manager else None


class Manager(User):
    employee_code: Mapped[str | None] = mapped_column(String(40))
    __mapper_args__ = {"polymorphic_identity": "manager"}


class Tenant(User):
    guardian_name: Mapped[str | None] = mapped_column(String(120))
    guardian_contact: Mapped[str | None] = mapped_column(String(30))
    emergency_contact: Mapped[str | None] = mapped_column(String(30))
    nid_number: Mapped[str | None] = mapped_column(String(20))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    occupation: Mapped[str | None] = mapped_column(String(100))
    institution: Mapped[str | None] = mapped_column(String(150))
    permanent_address: Mapped[str | None] = mapped_column(Text)
    __mapper_args__ = {"polymorphic_identity": "tenant"}


class MaintenanceStaff(User):
    specialty: Mapped[str | None] = mapped_column(String(60))
    __mapper_args__ = {"polymorphic_identity": "maintenance_staff"}


class Gatekeeper(User):
    shift: Mapped[str | None] = mapped_column(String(30))
    __mapper_args__ = {"polymorphic_identity": "gatekeeper"}


ROLE_CLASSES: dict[str, type[User]] = {
    "owner": Owner,
    "manager": Manager,
    "tenant": Tenant,
    "maintenance_staff": MaintenanceStaff,
    "gatekeeper": Gatekeeper,
}
