"""Property > Building > Floor > Room > Bed (feature 4, class diagram package 01).

Room keeps property_id and building_id copies so searches and permission checks do not
need long joins. Bed.status only marks a bed out of service ("maintenance"); whether a bed
is booked on given dates is decided by BedAllocation rows (see allocation.py).
"""

import uuid
from decimal import Decimal

from sqlalchemy import JSON, Boolean, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import Money, Timestamped, UUIDPk

PROPERTY_TYPES = ("hostel", "apartment", "mixed")
ROOM_TYPES = ("single", "double", "triple", "dormitory", "studio", "apartment")
ROOM_STATUSES = ("active", "maintenance", "inactive")
BED_STATUSES = ("available", "maintenance")


class Property(UUIDPk, Timestamped, Base):
    __tablename__ = "properties"

    name: Mapped[str] = mapped_column(String(150))
    property_type: Mapped[str] = mapped_column(String(20), default="hostel")
    address: Mapped[str] = mapped_column(String(255))
    city: Mapped[str] = mapped_column(String(80), default="Dhaka", index=True)
    area: Mapped[str | None] = mapped_column(String(80))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    description: Mapped[str | None] = mapped_column(Text)
    house_rules: Mapped[str | None] = mapped_column(Text)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    manager_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    manager = relationship("User", foreign_keys=[manager_id], lazy="joined")
    buildings: Mapped[list["Building"]] = relationship(
        back_populates="property", cascade="all, delete-orphan", order_by="Building.name"
    )

    def update_details(self, **fields) -> None:
        for key, value in fields.items():
            if value is not None and hasattr(self, key):
                setattr(self, key, value)

    @property
    def rules_list(self) -> list[str]:
        return [line.strip("-• ").strip() for line in (self.house_rules or "").splitlines() if line.strip()]


class Building(UUIDPk, Timestamped, Base):
    __tablename__ = "buildings"
    __table_args__ = (UniqueConstraint("property_id", "name"),)

    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))

    property: Mapped[Property] = relationship(back_populates="buildings")
    floors: Mapped[list["Floor"]] = relationship(
        back_populates="building", cascade="all, delete-orphan", order_by="Floor.floor_number"
    )

    def add_floor(self, floor_number: int) -> "Floor":
        floor = Floor(floor_number=floor_number)
        self.floors.append(floor)
        return floor


class Floor(UUIDPk, Timestamped, Base):
    __tablename__ = "floors"
    __table_args__ = (UniqueConstraint("building_id", "floor_number"),)

    building_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("buildings.id"), index=True)
    floor_number: Mapped[int] = mapped_column(Integer)

    building: Mapped[Building] = relationship(back_populates="floors")
    rooms: Mapped[list["Room"]] = relationship(back_populates="floor", cascade="all, delete-orphan", order_by="Room.room_number")

    def list_rooms(self) -> list["Room"]:
        return list(self.rooms)


class Room(UUIDPk, Timestamped, Base):
    __tablename__ = "rooms"
    __table_args__ = (UniqueConstraint("building_id", "room_number"),)

    floor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("floors.id"), index=True)
    building_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("buildings.id"), index=True)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id"), index=True)
    room_number: Mapped[str] = mapped_column(String(20))
    room_type: Mapped[str] = mapped_column(String(20), default="double")
    capacity: Mapped[int] = mapped_column(Integer, default=1)
    monthly_rent: Mapped[Decimal] = mapped_column(Money)  # rent per bed per month
    amenities: Mapped[list] = mapped_column(JSON, default=list)
    description: Mapped[str | None] = mapped_column(Text)
    photo_paths: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(20), default="active")

    def update_rent(self, amount: Decimal) -> None:
        if amount <= 0:
            raise ValueError("Rent must be positive")
        self.monthly_rent = amount

    @property
    def label(self) -> str:
        if self.building is None:
            return f"Room {self.room_number}"
        return f"Building {self.building.name}, Room {self.room_number}"

    # Relationships are declared after the methods because the name "property" below
    # would otherwise hide Python's @property decorator inside this class.
    floor: Mapped[Floor] = relationship(back_populates="rooms")
    building: Mapped[Building] = relationship(foreign_keys=[building_id], lazy="joined")
    property: Mapped[Property] = relationship(foreign_keys=[property_id], lazy="joined")
    beds: Mapped[list["Bed"]] = relationship(back_populates="room", cascade="all, delete-orphan", order_by="Bed.bed_number")


class Bed(UUIDPk, Timestamped, Base):
    __tablename__ = "beds"
    __table_args__ = (UniqueConstraint("room_id", "bed_number"),)

    room_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rooms.id"), index=True)
    bed_number: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), default="available")

    room: Mapped[Room] = relationship(back_populates="beds", lazy="joined")

    def mark_available(self) -> None:
        self.status = "available"

    def mark_maintenance(self) -> None:
        self.status = "maintenance"

    @property
    def property_id(self) -> uuid.UUID:
        return self.room.property_id

    @property
    def label(self) -> str:
        return f"{self.room.label}, Bed {self.bed_number}"
