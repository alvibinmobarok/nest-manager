"""RoomTransfer (feature 5, class diagram package 02). Status: pending -> approved | rejected | cancelled."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import timeutils
from app.core.database import Base
from app.core.errors import Conflict
from app.models.base import Money, Timestamped, UTCDateTime, UUIDPk


class RoomTransfer(UUIDPk, Timestamped, Base):
    __tablename__ = "room_transfers"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    from_allocation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bed_allocations.id"))
    from_bed_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("beds.id"))
    to_bed_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("beds.id"))
    effective_date: Mapped[date] = mapped_column(Date)
    reason: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    requested_at: Mapped[datetime] = mapped_column(UTCDateTime, default=timeutils.utcnow)
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    old_rent: Mapped[Decimal] = mapped_column(Money)
    new_rent: Mapped[Decimal] = mapped_column(Money)
    new_allocation_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("bed_allocations.id"))

    tenant = relationship("User", foreign_keys=[tenant_id], lazy="joined")
    from_bed = relationship("Bed", foreign_keys=[from_bed_id], lazy="joined")
    to_bed = relationship("Bed", foreign_keys=[to_bed_id], lazy="joined")

    def request(self) -> None:
        self.status = "pending"
        self.requested_at = timeutils.utcnow()

    def approve(self, manager_id: uuid.UUID, new_allocation_id: uuid.UUID) -> None:
        if self.status != "pending":
            raise Conflict("Only pending transfers can be approved.")
        self.status = "approved"
        self.decided_by_id, self.decided_at, self.new_allocation_id = manager_id, timeutils.utcnow(), new_allocation_id

    def reject(self, manager_id: uuid.UUID, reason: str) -> None:
        if self.status != "pending":
            raise Conflict("Only pending transfers can be rejected.")
        self.status = "rejected"
        self.decided_by_id, self.decided_at, self.rejection_reason = manager_id, timeutils.utcnow(), reason

    @property
    def rent_difference(self) -> Decimal:
        return self.new_rent - self.old_rent
