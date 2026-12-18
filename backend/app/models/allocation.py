"""BedAllocation: a tenant holding a bed for a date range (shared occupancy record).

It is the single source of truth for "is this bed taken on these dates?":
* reserved  - booking approved/confirmed, contract not accepted yet (blocks the bed)
* active    - contract accepted; the tenant lives there (blocks the bed, is billed)
* ended     - tenancy finished (move-out, transfer or end date passed)
* cancelled - reservation withdrawn

Date ranges are half-open: [start_date, end_date). end_date is the move-out day, so one
tenant can move out and the next move in on the same day.

On PostgreSQL an exclusion constraint makes double-booking impossible even if two
managers approve at the same moment. Services also check first, to give a clear message.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import DDL, CheckConstraint, Date, ForeignKey, Index, String, Uuid, event
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timeutils import overlap_days
from app.models.base import Money, Timestamped, UTCDateTime, UUIDPk

BLOCKING_STATUSES = ("reserved", "active")


class BedAllocation(UUIDPk, Timestamped, Base):
    __tablename__ = "bed_allocations"
    __table_args__ = (
        CheckConstraint("end_date > start_date", name="ck_allocation_dates"),
        Index("ix_bed_allocations_bed_dates", "bed_id", "start_date", "end_date"),
    )

    bed_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("beds.id"), index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    monthly_rent: Mapped[Decimal] = mapped_column(Money)
    status: Mapped[str] = mapped_column(String(20), default="reserved", index=True)
    source: Mapped[str] = mapped_column(String(20), default="booking")  # booking|waitlist|transfer|renewal|manual
    source_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    ended_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    bed = relationship("Bed", lazy="joined")
    tenant = relationship("User", lazy="joined")

    @property
    def is_blocking(self) -> bool:
        return self.status in BLOCKING_STATUSES

    def overlaps(self, start: date, end: date) -> bool:
        return self.start_date < end and start < self.end_date

    def days_within(self, period_start: date, period_end: date) -> int:
        return overlap_days(self.start_date, self.end_date, period_start, period_end)


# PostgreSQL-only safety net against double booking (Supabase supports btree_gist).
event.listen(
    BedAllocation.__table__,
    "after_create",
    DDL(
        """
        CREATE SCHEMA IF NOT EXISTS extensions;
        CREATE EXTENSION IF NOT EXISTS btree_gist WITH SCHEMA extensions;
        ALTER TABLE bed_allocations ADD CONSTRAINT ex_bed_allocations_no_overlap
        EXCLUDE USING gist (bed_id WITH =, daterange(start_date, end_date, '[)') WITH &&)
        WHERE (status IN ('reserved', 'active'));
        """
    ).execute_if(dialect="postgresql"),
)
