"""Bed allocation rules shared by booking, waitlist, transfers, contracts and move-out.

Every change publishes an event, e.g. "allocation.released" when a bed becomes free; the
waitlist (feature 2) listens to that to offer the bed to the next person automatically.
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import events, realtime, timeutils
from app.core.errors import BadRequest, Conflict, NotFound
from app.core.scheduler import scheduled_job
from app.models.allocation import BLOCKING_STATUSES, BedAllocation
from app.models.property import Bed, Room


class AllocationService:
    def __init__(self, db: Session):
        self.db = db

    # ---- queries ---------------------------------------------------------------------
    def overlapping(self, bed_id: uuid.UUID, start: date, end: date, exclude_id: uuid.UUID | None = None) -> list[BedAllocation]:
        stmt = select(BedAllocation).where(
            BedAllocation.bed_id == bed_id,
            BedAllocation.status.in_(BLOCKING_STATUSES),
            BedAllocation.start_date < end,
            BedAllocation.end_date > start,
        )
        if exclude_id is not None:
            stmt = stmt.where(BedAllocation.id != exclude_id)
        return list(self.db.scalars(stmt))

    def is_bed_free(self, bed_id: uuid.UUID, start: date, end: date, exclude_id: uuid.UUID | None = None) -> bool:
        return not self.overlapping(bed_id, start, end, exclude_id)

    def busy_bed_ids(self, start: date, end: date, bed_ids: list[uuid.UUID] | None = None) -> set[uuid.UUID]:
        stmt = select(BedAllocation.bed_id).where(
            BedAllocation.status.in_(BLOCKING_STATUSES),
            BedAllocation.start_date < end,
            BedAllocation.end_date > start,
        )
        if bed_ids is not None:
            stmt = stmt.where(BedAllocation.bed_id.in_(bed_ids))
        return set(self.db.scalars(stmt))

    def free_beds_in_room(self, room_id: uuid.UUID, start: date, end: date) -> list[Bed]:
        room = self.db.get(Room, room_id)
        if room is None or room.status != "active":
            return []
        beds = [b for b in room.beds if b.status == "available"]
        busy = self.busy_bed_ids(start, end, [b.id for b in beds])
        return [b for b in beds if b.id not in busy]

    def occupants(self, room_id: uuid.UUID, start: date, end: date, exclude_tenant: uuid.UUID | None = None) -> list[BedAllocation]:
        stmt = (
            select(BedAllocation)
            .join(Bed, Bed.id == BedAllocation.bed_id)
            .where(
                Bed.room_id == room_id,
                BedAllocation.status.in_(BLOCKING_STATUSES),
                BedAllocation.start_date < end,
                BedAllocation.end_date > start,
            )
        )
        if exclude_tenant is not None:
            stmt = stmt.where(BedAllocation.tenant_id != exclude_tenant)
        return list(self.db.scalars(stmt))

    def tenant_allocations(self, tenant_id: uuid.UUID, blocking_only: bool = False) -> list[BedAllocation]:
        stmt = select(BedAllocation).where(BedAllocation.tenant_id == tenant_id).order_by(BedAllocation.start_date.desc())
        if blocking_only:
            stmt = stmt.where(BedAllocation.status.in_(BLOCKING_STATUSES))
        return list(self.db.scalars(stmt))

    def current_for_tenant(self, tenant_id: uuid.UUID, on: date | None = None, include_upcoming: bool = True) -> BedAllocation | None:
        """The active allocation covering `on` (today), else the next upcoming one."""
        on = on or timeutils.today()
        rows = self.tenant_allocations(tenant_id, blocking_only=True)
        for a in rows:
            if a.status == "active" and a.start_date <= on < a.end_date:
                return a
        if include_upcoming:
            upcoming = [a for a in rows if a.start_date > on or (a.status == "reserved" and a.end_date > on)]
            if upcoming:
                return min(upcoming, key=lambda a: a.start_date)
        return None

    def get(self, allocation_id: uuid.UUID) -> BedAllocation:
        alloc = self.db.get(BedAllocation, allocation_id)
        if alloc is None:
            raise NotFound("Allocation not found.")
        return alloc

    # ---- changes ---------------------------------------------------------------------
    def reserve(
        self,
        bed_id: uuid.UUID,
        tenant_id: uuid.UUID,
        start: date,
        end: date,
        monthly_rent: Decimal,
        source: str = "booking",
        source_id: uuid.UUID | None = None,
        status: str = "reserved",
        ignore_tenant_overlap_with: uuid.UUID | None = None,
    ) -> BedAllocation:
        if end <= start:
            raise BadRequest("End date must be after start date.")
        bed = self.db.scalar(select(Bed).where(Bed.id == bed_id).with_for_update(of=Bed))
        if bed is None:
            raise NotFound("Bed not found.")
        if bed.status != "available" or bed.room.status != "active":
            raise Conflict(f"{bed.label} is not available (under maintenance or inactive).")
        clash = self.overlapping(bed_id, start, end)
        if clash:
            c = clash[0]
            raise Conflict(f"{bed.label} is already booked from {c.start_date} to {c.end_date}.")
        own = [
            a for a in self.tenant_allocations(tenant_id, blocking_only=True)
            if a.overlaps(start, end) and a.id != ignore_tenant_overlap_with
        ]
        if own:
            raise Conflict("This tenant already holds a bed for part of these dates.")
        alloc = BedAllocation(
            bed_id=bed_id, tenant_id=tenant_id, start_date=start, end_date=end,
            monthly_rent=monthly_rent, status=status, source=source, source_id=source_id,
        )
        try:
            with self.db.begin_nested():
                self.db.add(alloc)
                self.db.flush()
        except IntegrityError as exc:  # PostgreSQL exclusion constraint (simultaneous approvals)
            raise Conflict(f"{bed.label} was just booked by someone else.") from exc
        self._publish("allocation.activated" if status == "active" else "allocation.reserved", alloc)
        return alloc

    def activate(self, alloc: BedAllocation) -> BedAllocation:
        if alloc.status == "active":
            return alloc
        if alloc.status != "reserved":
            raise Conflict("Only a reserved bed can be activated.")
        alloc.status = "active"
        self.db.flush()
        self._publish("allocation.activated", alloc)
        return alloc

    def cancel(self, alloc: BedAllocation, reason: str | None = None) -> None:
        if alloc.status not in BLOCKING_STATUSES:
            return
        if alloc.status == "active" and alloc.start_date <= timeutils.today():
            raise Conflict("A tenancy in progress must end through move-out, not cancellation.")
        alloc.status = "cancelled"
        alloc.ended_at = timeutils.utcnow()
        self.db.flush()
        self._publish("allocation.released", alloc, reason=reason)

    def end(self, alloc: BedAllocation, end_date: date) -> None:
        """End a tenancy on end_date (move-out). Frees the bed from that day."""
        if alloc.status not in BLOCKING_STATUSES:
            raise Conflict("This allocation is not active.")
        if end_date <= alloc.start_date:
            alloc.status = "cancelled"
        else:
            alloc.end_date = min(alloc.end_date, end_date)
            alloc.status = "ended"
        alloc.ended_at = timeutils.utcnow()
        self.db.flush()
        self._publish("allocation.released", alloc)

    def extend(self, alloc: BedAllocation, new_end: date) -> BedAllocation:
        if alloc.status not in BLOCKING_STATUSES:
            raise Conflict("Only a current allocation can be extended.")
        if new_end <= alloc.end_date:
            raise BadRequest("The new end date must be after the current end date.")
        clash = self.overlapping(alloc.bed_id, alloc.end_date, new_end, exclude_id=alloc.id)
        if clash:
            raise Conflict(f"The bed is booked by someone else from {clash[0].start_date}; it cannot be extended.")
        alloc.end_date = new_end
        self.db.flush()
        self._publish("allocation.extended", alloc)
        return alloc

    def transfer(self, alloc: BedAllocation, to_bed_id: uuid.UUID, effective: date, new_rent: Decimal, source_id: uuid.UUID | None) -> BedAllocation:
        """Move a tenant to another bed from `effective` until the old end date."""
        if alloc.status not in BLOCKING_STATUSES:
            raise Conflict("Only a current allocation can be transferred.")
        if not (alloc.start_date <= effective < alloc.end_date):
            raise BadRequest("The transfer date must fall inside the current stay.")
        if to_bed_id == alloc.bed_id:
            raise BadRequest("Choose a different bed.")
        old_end, old_status = alloc.end_date, alloc.status
        if not self.is_bed_free(to_bed_id, effective, old_end):
            raise Conflict("The new bed is not free for the rest of the stay.")
        if effective == alloc.start_date:
            alloc.status = "cancelled"
        else:
            alloc.end_date = effective
            if effective <= timeutils.today():
                alloc.status = "ended"
        alloc.ended_at = timeutils.utcnow() if alloc.status != old_status else None
        self.db.flush()
        new_alloc = self.reserve(
            to_bed_id, alloc.tenant_id, effective, old_end, new_rent,
            source="transfer", source_id=source_id, status=old_status, ignore_tenant_overlap_with=alloc.id,
        )
        self._publish("allocation.released", alloc)
        events.publish(
            self.db, "allocation.transferred",
            old_allocation_id=alloc.id, new_allocation_id=new_alloc.id, tenant_id=alloc.tenant_id,
            new_bed_id=to_bed_id, new_rent=new_rent, effective_date=effective,
        )
        return new_alloc

    def close_finished(self) -> int:
        """Mark active allocations whose end date has passed as ended."""
        today = timeutils.today()
        rows = list(self.db.scalars(select(BedAllocation).where(BedAllocation.status == "active", BedAllocation.end_date <= today)))
        for alloc in rows:
            alloc.status = "ended"
            alloc.ended_at = timeutils.utcnow()
            self._publish("allocation.released", alloc)
        self.db.flush()
        return len(rows)

    # ---- helpers ---------------------------------------------------------------------
    def _publish(self, name: str, alloc: BedAllocation, **extra) -> None:
        bed = alloc.bed or self.db.get(Bed, alloc.bed_id)
        events.publish(
            self.db, name,
            allocation_id=alloc.id, bed_id=alloc.bed_id, room_id=bed.room_id, property_id=bed.room.property_id,
            tenant_id=alloc.tenant_id, start_date=alloc.start_date, end_date=alloc.end_date, **extra,
        )
        realtime.broadcast(self.db, "availability", "changed", {"room_id": str(bed.room_id), "property_id": str(bed.room.property_id)})


@scheduled_job("allocations.close_finished", "Mark tenancies whose end date has passed as ended", hour=0, minute=20)
def close_finished_job(db: Session) -> dict:
    return {"ended": AllocationService(db).close_finished()}
