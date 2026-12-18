"""Feature 5 - Room Transfer Requests (Sahid Hasan Mitul).

A tenant asks to move to another bed from a date. On approval the current stay is split:
the old bed is released from that date and a new allocation (with the new room's rent)
covers the rest of the stay. Billing prorates both automatically because it bills
allocations by days, and the transfer history is kept.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import events, timeutils
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.core.permissions import ensure_can_manage, managed_property_ids
from app.models.allocation import BedAllocation
from app.models.property import Bed, Room
from app.models.transfer import RoomTransfer
from app.models.user import User
from app.schemas.transfer import TransferCreate
from app.services.allocation_service import AllocationService


class TransferService:
    def __init__(self, db: Session):
        self.db = db
        self.allocations = AllocationService(db)

    def my_stay(self, tenant: User) -> BedAllocation | None:
        return self.allocations.current_for_tenant(tenant.id, include_upcoming=False)

    def options(self, tenant: User, effective_date) -> list[dict]:
        """Free beds in the same property for the rest of the tenant's stay."""
        stay = self.my_stay(tenant)
        if stay is None:
            raise BadRequest("You do not have an active stay.")
        if not (stay.start_date <= effective_date < stay.end_date):
            raise BadRequest("The date must be within your current stay.")
        rooms = self.db.scalars(select(Room).where(Room.property_id == stay.bed.room.property_id, Room.status == "active"))
        out = []
        for room in rooms:
            for bed in self.allocations.free_beds_in_room(room.id, effective_date, stay.end_date):
                if bed.id == stay.bed_id:
                    continue
                out.append({
                    "bed_id": bed.id, "label": bed.label, "room_type": room.room_type, "monthly_rent": room.monthly_rent,
                    "rent_difference": room.monthly_rent - stay.monthly_rent,
                })
        return sorted(out, key=lambda o: (o["monthly_rent"], o["label"]))

    def request(self, tenant: User, data: TransferCreate) -> RoomTransfer:
        if tenant.role != "tenant":
            raise Forbidden("Only tenants can request a transfer.")
        stay = self.my_stay(tenant)
        if stay is None:
            raise BadRequest("You do not have an active stay to transfer.")
        if data.effective_date < timeutils.today():
            raise BadRequest("The transfer date cannot be in the past.")
        if not (stay.start_date <= data.effective_date < stay.end_date):
            raise BadRequest("The transfer date must be within your current stay.")
        to_bed = self.db.get(Bed, data.to_bed_id)
        if to_bed is None or to_bed.room.property_id != stay.bed.room.property_id:
            raise BadRequest("Choose a bed in the same property.")
        if to_bed.id == stay.bed_id:
            raise BadRequest("You already live in this bed.")
        if not self.allocations.is_bed_free(to_bed.id, data.effective_date, stay.end_date) or to_bed.status != "available":
            raise Conflict("That bed is not free for the rest of your stay.")
        pending = self.db.scalar(select(RoomTransfer.id).where(RoomTransfer.tenant_id == tenant.id, RoomTransfer.status == "pending"))
        if pending:
            raise Conflict("You already have a pending transfer request.")
        transfer = RoomTransfer(
            tenant_id=tenant.id, from_allocation_id=stay.id, from_bed_id=stay.bed_id, to_bed_id=to_bed.id,
            effective_date=data.effective_date, reason=data.reason, old_rent=stay.monthly_rent, new_rent=to_bed.room.monthly_rent,
        )
        transfer.request()
        self.db.add(transfer)
        self.db.flush()
        events.announce(
            self.db, "transfer.requested", title="Room transfer request",
            message=f"{tenant.full_name} wants to move from {stay.bed.label} to {to_bed.label} on {data.effective_date}.",
            audience={"roles": ["manager", "owner"], "property_id": to_bed.room.property_id},
            link="/transfers", category="booking", actor_id=tenant.id,
        )
        return transfer

    def approve(self, manager: User, transfer_id: uuid.UUID) -> RoomTransfer:
        transfer = self._get_managed(manager, transfer_id)
        if transfer.status != "pending":
            raise Conflict("Only pending transfers can be approved.")
        stay = self.allocations.get(transfer.from_allocation_id)
        if stay.status not in ("active", "reserved"):
            raise Conflict("The tenant's stay is no longer active.")
        if transfer.effective_date < timeutils.today():
            raise Conflict("The requested date has passed. Ask the tenant for a new request.")
        new_alloc = self.allocations.transfer(stay, transfer.to_bed_id, transfer.effective_date, transfer.to_bed.room.monthly_rent, transfer.id)
        transfer.new_rent = new_alloc.monthly_rent
        transfer.approve(manager.id, new_alloc.id)
        self.db.flush()
        diff = transfer.rent_difference
        change = "no change in rent" if diff == 0 else (f"rent goes up by {diff}" if diff > 0 else f"rent goes down by {-diff}")
        events.announce(
            self.db, "transfer.approved", title="Room transfer approved",
            message=f"You will move to {transfer.to_bed.label} on {transfer.effective_date} ({change}).",
            recipients=[transfer.tenant_id], link="/transfers", category="booking", actor_id=manager.id,
        )
        return transfer

    def reject(self, manager: User, transfer_id: uuid.UUID, reason: str) -> RoomTransfer:
        transfer = self._get_managed(manager, transfer_id)
        transfer.reject(manager.id, reason.strip())
        self.db.flush()
        events.announce(
            self.db, "transfer.rejected", title="Room transfer declined",
            message=f"Your request to move to {transfer.to_bed.label} was declined: {transfer.rejection_reason}",
            recipients=[transfer.tenant_id], link="/transfers", category="booking", actor_id=manager.id,
        )
        return transfer

    def cancel(self, tenant: User, transfer_id: uuid.UUID) -> RoomTransfer:
        transfer = self.db.get(RoomTransfer, transfer_id)
        if transfer is None or transfer.tenant_id != tenant.id:
            raise NotFound("Transfer not found.")
        if transfer.status != "pending":
            raise Conflict("Only pending requests can be cancelled.")
        transfer.status = "cancelled"
        self.db.flush()
        return transfer

    def history(self, user: User) -> list[RoomTransfer]:
        stmt = select(RoomTransfer).order_by(RoomTransfer.requested_at.desc())
        if user.role == "tenant":
            stmt = stmt.where(RoomTransfer.tenant_id == user.id)
        else:
            ids = managed_property_ids(self.db, user)
            if ids is not None:
                stmt = stmt.join(Bed, Bed.id == RoomTransfer.to_bed_id).join(Room, Room.id == Bed.room_id).where(Room.property_id.in_(ids))
        return list(self.db.scalars(stmt))

    def _get_managed(self, manager: User, transfer_id: uuid.UUID) -> RoomTransfer:
        transfer = self.db.get(RoomTransfer, transfer_id)
        if transfer is None:
            raise NotFound("Transfer not found.")
        ensure_can_manage(self.db, manager, transfer.to_bed.room.property_id)
        return transfer

    @staticmethod
    def to_out(t: RoomTransfer) -> dict:
        return {
            "id": t.id, "status": t.status, "tenant": t.tenant, "from_bed": t.from_bed.label, "to_bed": t.to_bed.label,
            "to_bed_id": t.to_bed_id, "effective_date": t.effective_date, "reason": t.reason, "requested_at": t.requested_at,
            "decided_at": t.decided_at, "rejection_reason": t.rejection_reason, "old_rent": t.old_rent, "new_rent": t.new_rent,
            "rent_difference": t.rent_difference, "property_name": t.to_bed.room.property.name,
        }

    @staticmethod
    def stay_out(a: BedAllocation) -> dict:
        return {
            "allocation_id": a.id, "bed_id": a.bed_id, "bed_label": a.bed.label, "property_id": a.bed.room.property_id,
            "property_name": a.bed.room.property.name, "start_date": a.start_date, "end_date": a.end_date,
            "monthly_rent": a.monthly_rent, "status": a.status,
        }
