"""Feature 18 - Real-Time Notification System (Md Ashfaqul Awal).

Observer pattern: this module subscribes to *every* domain event. When an event carries
a "notification" part (see core.events.announce) it:
  1. resolves who should hear about it (explicit user ids and/or an audience such as
     "the managers of property X" or "all owners"),
  2. leaves out the person who caused the event,
  3. skips duplicates (same dedupe key for the same user, e.g. a daily reminder job
     running twice), and
  4. stores one Notification row per person.
Delivery is real-time: the browser subscribes to INSERTs on the notifications table
through Supabase Realtime (Row Level Security lets each user see only their own rows).
Offline dev mode falls back to polling the unread count.

Events come from all four members' modules: booking decisions, contracts, new bills,
payment deadlines, maintenance progress, visitor arrivals, expiry reminders, ...
"""

import uuid
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core import events, timeutils
from app.core.errors import NotFound
from app.models.notification import Notification
from app.models.user import User


class NotificationService:
    def __init__(self, db: Session):
        self.db = db

    # ---- audience ------------------------------------------------------------------
    def resolve_audience(self, audience: dict[str, Any] | None) -> set[uuid.UUID]:
        if not audience:
            return set()
        roles = set(audience.get("roles") or [])
        property_id = audience.get("property_id")
        ids: set[uuid.UUID] = set()
        if "owner" in roles:
            ids |= set(self.db.scalars(select(User.id).where(User.role == "owner", User.is_active.is_(True))))
        if "manager" in roles:
            if property_id:
                from app.models.property import Property

                prop = self.db.get(Property, property_id)
                if prop is not None and prop.manager_id:
                    ids.add(prop.manager_id)
                elif prop is not None:  # no manager assigned: tell the owners instead
                    ids |= set(self.db.scalars(select(User.id).where(User.role == "owner", User.is_active.is_(True))))
            else:
                ids |= set(self.db.scalars(select(User.id).where(User.role == "manager", User.is_active.is_(True))))
        for staff_role in ("maintenance_staff", "gatekeeper"):
            if staff_role in roles:
                stmt = select(User.id).where(User.role == staff_role, User.is_active.is_(True))
                if property_id:
                    stmt = stmt.where((User.work_property_id == property_id) | (User.work_property_id.is_(None)))
                ids |= set(self.db.scalars(stmt))
        if "tenant" in roles and property_id:
            from app.models.allocation import BedAllocation
            from app.models.property import Bed, Room

            today = timeutils.today()
            ids |= set(self.db.scalars(
                select(BedAllocation.tenant_id).join(Bed, Bed.id == BedAllocation.bed_id).join(Room, Room.id == Bed.room_id).where(
                    Room.property_id == property_id, BedAllocation.status == "active", BedAllocation.end_date > today,
                )
            ))
        return ids

    # ---- dispatch ------------------------------------------------------------------
    def dispatch(self, event_name: str, spec: dict[str, Any]) -> list[Notification]:
        recipients = {uuid.UUID(str(r)) for r in spec.get("recipients") or []}
        recipients |= self.resolve_audience(spec.get("audience"))
        actor = spec.get("actor_id")
        if actor is not None:
            recipients.discard(uuid.UUID(str(actor)))
        created = []
        dedupe = spec.get("dedupe_key")
        for user_id in recipients:
            if dedupe and self.db.scalar(select(Notification.id).where(Notification.user_id == user_id, Notification.dedupe_key == dedupe)):
                continue
            note = Notification(
                user_id=user_id, type=event_name, category=spec.get("category") or "general",
                title=str(spec["title"])[:150], message=str(spec["message"]), link=spec.get("link"),
                priority=spec.get("priority") or "normal", dedupe_key=dedupe,
            )
            note.dispatch()
            self.db.add(note)
            created.append(note)
        self.db.flush()
        return created

    # ---- user actions ----------------------------------------------------------------
    def list_for(self, user: User, unread_only: bool = False, limit: int = 30) -> list[Notification]:
        stmt = select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(min(limit, 100))
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        return list(self.db.scalars(stmt))

    def unread_count(self, user: User) -> int:
        return self.db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user.id, Notification.is_read.is_(False))) or 0

    def mark_read(self, user: User, notification_id: uuid.UUID) -> Notification:
        note = self.db.get(Notification, notification_id)
        if note is None or note.user_id != user.id:
            raise NotFound("Notification not found.")
        note.mark_read()
        self.db.flush()
        return note

    def mark_all_read(self, user: User) -> int:
        result = self.db.execute(
            update(Notification).where(Notification.user_id == user.id, Notification.is_read.is_(False))
            .values(is_read=True, read_at=timeutils.utcnow())
        )
        self.db.flush()
        return result.rowcount or 0

    def delete(self, user: User, notification_id: uuid.UUID) -> None:
        note = self.db.get(Notification, notification_id)
        if note is None or note.user_id != user.id:
            raise NotFound("Notification not found.")
        self.db.delete(note)
        self.db.flush()


@events.subscribe("*")
def _notify(db: Session, event: events.Event) -> None:
    spec = event.get("notification")
    if spec and spec.get("title") and spec.get("message"):
        NotificationService(db).dispatch(event.name, spec)
