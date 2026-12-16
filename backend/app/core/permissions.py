"""Who may manage which property.

* Owner: every property (one organisation).
* Manager: properties where properties.manager_id is that manager.
* Maintenance staff / gatekeeper: their work_property_id (or all if not set).
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Forbidden
from app.models.user import User


def managed_property_ids(db: Session, user: User) -> list[uuid.UUID] | None:
    """None means "all properties"; otherwise the list of property ids."""
    if user.role == "owner":
        return None
    if user.role == "manager":
        from app.models.property import Property

        return list(db.scalars(select(Property.id).where(Property.manager_id == user.id)))
    if user.role in ("maintenance_staff", "gatekeeper"):
        return None if user.work_property_id is None else [user.work_property_id]
    return []


def can_manage_property(db: Session, user: User, property_id: uuid.UUID | None) -> bool:
    if user.role not in ("owner", "manager"):
        return False
    ids = managed_property_ids(db, user)
    return ids is None or property_id in ids


def ensure_can_manage(db: Session, user: User, property_id: uuid.UUID | None) -> None:
    if not can_manage_property(db, user, property_id):
        raise Forbidden("You do not manage this property.")


def ensure_works_at(db: Session, user: User, property_id: uuid.UUID | None) -> None:
    """Staff (or managers) acting on a property they are attached to."""
    ids = managed_property_ids(db, user)
    if ids is not None and property_id not in ids:
        raise Forbidden("This property is not assigned to you.")
