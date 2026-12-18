"""RoomAsset (feature 10, class diagram package 01): furniture and appliances per room."""

import uuid
from decimal import Decimal

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.errors import BadRequest
from app.models.base import Money, Timestamped, UUIDPk

ASSET_CATEGORIES = ("furniture", "appliance", "electronics", "fixture", "other")
ASSET_CONDITIONS = ("good", "fair", "damaged", "missing")
CONDITION_RANK = {"good": 0, "fair": 1, "damaged": 2, "missing": 3}


class RoomAsset(UUIDPk, Timestamped, Base):
    __tablename__ = "room_assets"

    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(20), default="furniture")
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    condition: Mapped[str] = mapped_column(String(20), default="good")
    unit_cost: Mapped[Decimal] = mapped_column(Money, default=0)  # replacement cost, used for damage charges
    notes: Mapped[str | None] = mapped_column(Text)

    room = relationship("Room", lazy="joined")

    def update_condition(self, condition: str, notes: str | None = None) -> None:
        if condition not in ASSET_CONDITIONS:
            raise BadRequest("Unknown condition.")
        self.condition = condition
        if notes is not None:
            self.notes = notes

    def adjust_quantity(self, delta: int) -> None:
        if self.quantity + delta < 0:
            raise BadRequest("Quantity cannot go below zero.")
        self.quantity += delta

    @property
    def replacement_value(self) -> Decimal:
        return (self.unit_cost or Decimal("0")) * self.quantity
