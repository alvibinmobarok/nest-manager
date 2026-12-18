"""Feature 10 - Room Asset & Inventory Tracking (Alvi Bin Mobarok).

Each room lists its furniture and appliances with quantity, condition and replacement
cost. Damaged or missing items are flagged per property, and at move-out the check-out
inspection (feature 8) uses the replacement cost to suggest deposit deductions.
"""

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import Forbidden, get_or_404
from app.core.permissions import ensure_can_manage, managed_property_ids
from app.models.asset import RoomAsset
from app.models.property import Room
from app.models.user import User
from app.schemas.asset import AssetCreate, AssetUpdate


class AssetService:
    def __init__(self, db: Session):
        self.db = db

    def _check_read(self, user: User, property_id: uuid.UUID) -> None:
        if user.role == "tenant":
            raise Forbidden("Not allowed.")
        ids = managed_property_ids(self.db, user)
        if ids is not None and property_id not in ids:
            raise Forbidden("This property is not assigned to you.")

    def list_assets(self, user: User, room_id: uuid.UUID | None = None, property_id: uuid.UUID | None = None, condition: str | None = None) -> list[RoomAsset]:
        stmt = select(RoomAsset).join(Room, Room.id == RoomAsset.room_id).order_by(Room.room_number, RoomAsset.name)
        if room_id:
            room = get_or_404(self.db, Room, room_id, "Room")
            self._check_read(user, room.property_id)
            stmt = stmt.where(RoomAsset.room_id == room_id)
        elif property_id:
            self._check_read(user, property_id)
            stmt = stmt.where(Room.property_id == property_id)
        else:
            ids = managed_property_ids(self.db, user)
            if user.role == "tenant":
                raise Forbidden("Not allowed.")
            if ids is not None:
                stmt = stmt.where(Room.property_id.in_(ids))
        if condition:
            stmt = stmt.where(RoomAsset.condition == condition)
        return list(self.db.scalars(stmt))

    def create(self, user: User, room_id: uuid.UUID, data: AssetCreate) -> RoomAsset:
        room = get_or_404(self.db, Room, room_id, "Room")
        ensure_can_manage(self.db, user, room.property_id)
        asset = RoomAsset(room_id=room.id, **data.model_dump())
        self.db.add(asset)
        self.db.flush()
        return asset

    def update(self, user: User, asset_id: uuid.UUID, data: AssetUpdate) -> RoomAsset:
        asset = self._managed(user, asset_id)
        values = data.model_dump(exclude_unset=True)
        if "condition" in values and values["condition"]:
            asset.update_condition(values.pop("condition"), values.pop("notes", None))
        for key, value in values.items():
            if value is not None:
                setattr(asset, key, value)
        self.db.flush()
        return asset

    def adjust(self, user: User, asset_id: uuid.UUID, delta: int) -> RoomAsset:
        asset = self._managed(user, asset_id)
        asset.adjust_quantity(delta)
        self.db.flush()
        return asset

    def delete(self, user: User, asset_id: uuid.UUID) -> None:
        asset = self._managed(user, asset_id)
        self.db.delete(asset)
        self.db.flush()

    def summary(self, user: User, property_id: uuid.UUID | None = None) -> dict:
        assets = self.list_assets(user, property_id=property_id)
        by_condition = {c: 0 for c in ("good", "fair", "damaged", "missing")}
        for a in assets:
            by_condition[a.condition] = by_condition.get(a.condition, 0) + a.quantity
        attention = [a for a in assets if a.condition in ("damaged", "missing")]
        loss = sum((a.replacement_value for a in attention), Decimal("0"))
        return {
            "total_items": sum(a.quantity for a in assets), "by_condition": by_condition,
            "attention": [self.to_out(a) for a in attention], "estimated_loss": loss,
        }

    def _managed(self, user: User, asset_id: uuid.UUID) -> RoomAsset:
        asset = get_or_404(self.db, RoomAsset, asset_id, "Asset")
        ensure_can_manage(self.db, user, asset.room.property_id)
        return asset

    @staticmethod
    def to_out(a: RoomAsset) -> dict:
        return {
            "id": a.id, "room_id": a.room_id, "room_label": a.room.label, "property_id": a.room.property_id, "name": a.name,
            "category": a.category, "quantity": a.quantity, "condition": a.condition, "unit_cost": a.unit_cost,
            "replacement_value": a.replacement_value, "notes": a.notes, "updated_at": a.updated_at,
        }
