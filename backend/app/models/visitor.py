"""VisitingRule, VisitorApproval and VisitorLog (feature 19, class diagram package 05).

Approval status: pending (overnight stays waiting for the manager) | approved -> checked_in
-> completed ; approved/pending -> cancelled | rejected | expired
"""

import secrets
import uuid
from datetime import date, datetime, time

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import timeutils
from app.core.database import Base
from app.core.errors import Conflict
from app.models.base import Timestamped, UTCDateTime, UUIDPk

PASS_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I confusion at the gate


def new_pass_code() -> str:
    return "".join(secrets.choice(PASS_ALPHABET) for _ in range(6))


class VisitingRule(UUIDPk, Timestamped, Base):
    __tablename__ = "visiting_rules"

    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id"), unique=True)
    visiting_start: Mapped[time] = mapped_column(Time, default=time(9, 0))
    visiting_end: Mapped[time] = mapped_column(Time, default=time(21, 0))
    max_visitors_per_day: Mapped[int] = mapped_column(Integer, default=3)
    overnight_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    overnight_requires_approval: Mapped[bool] = mapped_column(Boolean, default=True)
    max_overnight_per_month: Mapped[int] = mapped_column(Integer, default=2)

    def within_hours(self, at: time) -> bool:
        return self.visiting_start <= at <= self.visiting_end


class VisitorApproval(UUIDPk, Timestamped, Base):
    __tablename__ = "visitor_approvals"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id"), index=True)
    visitor_name: Mapped[str] = mapped_column(String(120))
    visitor_phone: Mapped[str | None] = mapped_column(String(30))
    relation: Mapped[str | None] = mapped_column(String(60))
    purpose: Mapped[str | None] = mapped_column(String(255))
    visit_date: Mapped[date] = mapped_column(Date, index=True)
    expected_time: Mapped[time | None] = mapped_column(Time)
    overnight: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="approved", index=True)
    pass_code: Mapped[str] = mapped_column(String(8), index=True, default=new_pass_code)
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    decision_note: Mapped[str | None] = mapped_column(Text)

    tenant = relationship("User", foreign_keys=[tenant_id], lazy="joined")

    def request_approval(self, needs_manager: bool) -> None:
        self.status = "pending" if needs_manager else "approved"

    def approve(self, manager_id: uuid.UUID, note: str | None = None) -> None:
        if self.status != "pending":
            raise Conflict("Only pending requests can be approved.")
        self.status, self.decided_by_id, self.decision_note = "approved", manager_id, note

    def reject(self, manager_id: uuid.UUID, note: str) -> None:
        if self.status != "pending":
            raise Conflict("Only pending requests can be rejected.")
        self.status, self.decided_by_id, self.decision_note = "rejected", manager_id, note

    def cancel(self) -> None:
        if self.status not in ("pending", "approved"):
            raise Conflict("This visit can no longer be cancelled.")
        self.status = "cancelled"


class VisitorLog(UUIDPk, Timestamped, Base):
    __tablename__ = "visitor_logs"

    approval_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("visitor_approvals.id"), index=True)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id"), index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    visitor_name: Mapped[str] = mapped_column(String(120))
    visitor_phone: Mapped[str | None] = mapped_column(String(30))
    entry_at: Mapped[datetime] = mapped_column(UTCDateTime)
    exit_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    late_exit: Mapped[bool] = mapped_column(Boolean, default=False)
    recorded_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    note: Mapped[str | None] = mapped_column(Text)

    tenant = relationship("User", foreign_keys=[tenant_id], lazy="joined")

    def check_in(self) -> None:
        self.entry_at = timeutils.utcnow()

    def check_out(self, late: bool) -> None:
        if self.exit_at is not None:
            raise Conflict("This visitor has already left.")
        self.exit_at = timeutils.utcnow()
        self.late_exit = late
