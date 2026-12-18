"""Complaint and RuleViolation (feature 20, class diagram package 05).

Complaint status: open -> in_progress -> resolved -> closed (after the tenant's rating)
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import timeutils
from app.core.database import Base
from app.core.errors import BadRequest, Conflict
from app.models.base import Money, Timestamped, UTCDateTime, UUIDPk

COMPLAINT_CATEGORIES = ("noise", "cleanliness", "security", "facility", "staff", "neighbour", "food", "other")


class Complaint(UUIDPk, Timestamped, Base):
    __tablename__ = "complaints"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id"), index=True)
    category: Mapped[str] = mapped_column(String(20))
    subject: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)
    response: Mapped[str | None] = mapped_column(Text)
    responded_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    responded_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    escalated: Mapped[bool] = mapped_column(Boolean, default=False)
    escalated_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    rating: Mapped[int | None] = mapped_column(Integer)
    feedback: Mapped[str | None] = mapped_column(Text)

    tenant = relationship("User", foreign_keys=[tenant_id], lazy="joined")

    def submit(self) -> None:
        if self.category not in COMPLAINT_CATEGORIES:
            self.category = "other"
        self.status = "open"

    def escalate(self) -> None:
        if self.status in ("resolved", "closed") or self.escalated:
            return
        self.escalated, self.escalated_at = True, timeutils.utcnow()

    def respond(self, manager_id: uuid.UUID, response: str, resolve: bool) -> None:
        if self.status in ("resolved", "closed"):
            raise Conflict("This complaint is already resolved.")
        self.response, self.responded_by_id, self.responded_at = response, manager_id, timeutils.utcnow()
        self.status = "resolved" if resolve else "in_progress"
        if resolve:
            self.resolved_at = timeutils.utcnow()

    def rate(self, rating: int, feedback: str | None) -> None:
        if self.status != "resolved":
            raise Conflict("You can rate a complaint once it is resolved.")
        if not 1 <= rating <= 5:
            raise BadRequest("Rating must be 1 to 5.")
        self.rating, self.feedback, self.status = rating, feedback, "closed"


class RuleViolation(UUIDPk, Timestamped, Base):
    __tablename__ = "rule_violations"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id"), index=True)
    rule: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text)
    occurred_on: Mapped[date] = mapped_column(Date)
    action: Mapped[str] = mapped_column(String(10))  # warning | fine
    fine_amount: Mapped[Decimal] = mapped_column(Money, default=0)
    warning_number: Mapped[int] = mapped_column(Integer, default=1)
    recorded_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    billed_invoice_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)  # set by billing (no FK: billing is another module)
    billed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    tenant = relationship("User", foreign_keys=[tenant_id], lazy="joined")

    def issue_warning(self, number: int) -> None:
        self.action, self.fine_amount, self.warning_number = "warning", Decimal("0"), number

    def impose_fine(self, amount: Decimal, number: int) -> None:
        if amount <= 0:
            raise BadRequest("A fine must be more than zero.")
        self.action, self.fine_amount, self.warning_number = "fine", amount, number
