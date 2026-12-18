"""Feature 4 - Property & Room Management (Sahid Hasan Mitul).

Managers create properties > buildings > floors > rooms > beds, set type, capacity, rent,
amenities and status, and see which beds are occupied, reserved or free today.
"""

import string
import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import events, timeutils
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound, get_or_404
from app.core.permissions import ensure_can_manage, ensure_works_at, managed_property_ids
from app.core.storage import file_url, validate_user_path
from app.models.allocation import BLOCKING_STATUSES, BedAllocation
from app.models.property import Bed, Building, Floor, Property, Room
from app.models.user import Manager, User
from app.schemas.property import BuildingCreate, FloorCreate, PropertyCreate, PropertyUpdate, RoomCreate, RoomUpdate


class PropertyService:
    def __init__(self, db: Session):
        self.db = db

    # ---- properties --------------------------------------------------------------
    def list_for(self, user: User) -> list[Property]:
        stmt = select(Property).order_by(Property.name)
        if user.role == "tenant":
            stmt = stmt.where(Property.is_active.is_(True))
        else:
            ids = managed_property_ids(self.db, user)
            if ids is not None:
                stmt = stmt.where(Property.id.in_(ids))
        return list(self.db.scalars(stmt))

    def get(self, property_id: uuid.UUID) -> Property:
        return get_or_404(self.db, Property, property_id, "Property")

    def create(self, owner: User, data: PropertyCreate) -> Property:
        if owner.role != "owner":
            raise Forbidden("Only the owner can add properties.")
        prop = Property(**data.model_dump(), owner_id=owner.id)
        self.db.add(prop)
        self.db.flush()
        return prop

    def update(self, user: User, property_id: uuid.UUID, data: PropertyUpdate) -> Property:
        prop = self.get(property_id)
        ensure_can_manage(self.db, user, prop.id)
        prop.update_details(**data.model_dump(exclude_unset=True))
        self.db.flush()
        return prop

    def delete(self, owner: User, property_id: uuid.UUID) -> None:
        if owner.role != "owner":
            raise Forbidden("Only the owner can delete properties.")
        prop = self.get(property_id)
        if self._has_allocation_history(Room.property_id == prop.id):
            raise Conflict("This property has booking history. Mark it inactive instead of deleting it.")
        self.db.delete(prop)
        self.db.flush()

    def assign_manager(self, owner: User, property_id: uuid.UUID, manager_id: uuid.UUID | None) -> Property:
        if owner.role != "owner":
            raise Forbidden("Only the owner can assign managers.")
        prop = self.get(property_id)
        manager = None
        if manager_id is not None:
            manager = self.db.get(User, manager_id)
            if not isinstance(manager, Manager) or not manager.is_active:
                raise BadRequest("Choose an active manager account.")
        owner.assign_manager(prop, manager)
        self.db.flush()
        return prop

    # ---- buildings and floors ----------------------------------------------------
    def add_building(self, user: User, property_id: uuid.UUID, data: BuildingCreate) -> Building:
        prop = self.get(property_id)
        ensure_can_manage(self.db, user, prop.id)
        if any(b.name.lower() == data.name.lower() for b in prop.buildings):
            raise Conflict("A building with this name already exists.")
        building = Building(property_id=prop.id, name=data.name.strip())
        self.db.add(building)
        self.db.flush()
        return building

    def rename_building(self, user: User, building_id: uuid.UUID, data: BuildingCreate) -> Building:
        building = get_or_404(self.db, Building, building_id, "Building")
        ensure_can_manage(self.db, user, building.property_id)
        building.name = data.name.strip()
        self.db.flush()
        return building

    def delete_building(self, user: User, building_id: uuid.UUID) -> None:
        building = get_or_404(self.db, Building, building_id, "Building")
        ensure_can_manage(self.db, user, building.property_id)
        if self._has_allocation_history(Room.building_id == building.id):
            raise Conflict("Rooms in this building have booking history; it cannot be deleted.")
        self.db.delete(building)
        self.db.flush()

    def add_floor(self, user: User, building_id: uuid.UUID, data: FloorCreate) -> Floor:
        building = get_or_404(self.db, Building, building_id, "Building")
        ensure_can_manage(self.db, user, building.property_id)
        if any(f.floor_number == data.floor_number for f in building.floors):
            raise Conflict("This floor already exists.")
        floor = building.add_floor(data.floor_number)
        self.db.flush()
        return floor

    def delete_floor(self, user: User, floor_id: uuid.UUID) -> None:
        floor = get_or_404(self.db, Floor, floor_id, "Floor")
        ensure_can_manage(self.db, user, floor.building.property_id)
        if self._has_allocation_history(Room.floor_id == floor.id):
            raise Conflict("Rooms on this floor have booking history; it cannot be deleted.")
        self.db.delete(floor)
        self.db.flush()

    # ---- rooms and beds ----------------------------------------------------------
    def add_room(self, user: User, floor_id: uuid.UUID, data: RoomCreate) -> Room:
        floor = get_or_404(self.db, Floor, floor_id, "Floor")
        building = floor.building
        ensure_can_manage(self.db, user, building.property_id)
        exists = self.db.scalar(select(Room.id).where(Room.building_id == building.id, Room.room_number == data.room_number))
        if exists:
            raise Conflict(f"Room {data.room_number} already exists in {building.name}.")
        room = Room(
            floor_id=floor.id, building_id=building.id, property_id=building.property_id,
            room_number=data.room_number.strip(), room_type=data.room_type, capacity=data.capacity,
            monthly_rent=data.monthly_rent, amenities=sorted(set(data.amenities)), description=data.description,
            photo_paths=[],
        )
        for i in range(data.capacity):
            room.beds.append(Bed(bed_number=self._bed_label(i)))
        self.db.add(room)
        self.db.flush()
        return room

    def get_room(self, room_id: uuid.UUID) -> Room:
        return get_or_404(self.db, Room, room_id, "Room")

    def update_room(self, user: User, room_id: uuid.UUID, data: RoomUpdate) -> Room:
        room = self.get_room(room_id)
        ensure_can_manage(self.db, user, room.property_id)
        values = data.model_dump(exclude_unset=True)
        if "monthly_rent" in values and values["monthly_rent"] is not None:
            room.update_rent(values.pop("monthly_rent"))
        if "amenities" in values and values["amenities"] is not None:
            values["amenities"] = sorted(set(values["amenities"]))
        was_active = room.status == "active"
        for key, value in values.items():
            if value is not None:
                setattr(room, key, value)
        self.db.flush()
        if not was_active and room.status == "active":
            events.publish(self.db, "room.available", room_id=room.id, property_id=room.property_id)
        return room

    def delete_room(self, user: User, room_id: uuid.UUID) -> None:
        room = self.get_room(room_id)
        ensure_can_manage(self.db, user, room.property_id)
        if self._has_allocation_history(Room.id == room.id):
            raise Conflict("This room has booking history. Set its status to inactive instead.")
        self.db.delete(room)
        self.db.flush()

    def add_bed(self, user: User, room_id: uuid.UUID, bed_number: str | None) -> Bed:
        room = self.get_room(room_id)
        ensure_can_manage(self.db, user, room.property_id)
        existing = {b.bed_number for b in room.beds}
        label = (bed_number or "").strip() or next(self._bed_label(i) for i in range(100) if self._bed_label(i) not in existing)
        if label in existing:
            raise Conflict(f"Bed {label} already exists in this room.")
        bed = Bed(room_id=room.id, bed_number=label)
        room.beds.append(bed)
        room.capacity = len(room.beds)
        self.db.flush()
        events.publish(self.db, "room.available", room_id=room.id, property_id=room.property_id)
        return bed

    def set_bed_status(self, user: User, bed_id: uuid.UUID, status: str) -> Bed:
        bed = get_or_404(self.db, Bed, bed_id, "Bed")
        ensure_can_manage(self.db, user, bed.room.property_id)
        if status == "maintenance" and self._bed_busy_now(bed.id):
            raise Conflict("Someone is living in this bed. Transfer them before marking it for maintenance.")
        if status == "available":
            bed.mark_available()
        else:
            bed.mark_maintenance()
        self.db.flush()
        if status == "available":
            events.publish(self.db, "room.available", room_id=bed.room_id, property_id=bed.room.property_id)
        return bed

    def delete_bed(self, user: User, bed_id: uuid.UUID) -> None:
        bed = get_or_404(self.db, Bed, bed_id, "Bed")
        room = bed.room
        ensure_can_manage(self.db, user, room.property_id)
        if self.db.scalar(select(func.count(BedAllocation.id)).where(BedAllocation.bed_id == bed.id)):
            raise Conflict("This bed has booking history. Mark it for maintenance instead.")
        room.beds.remove(bed)
        self.db.delete(bed)
        room.capacity = max(1, len(room.beds))
        self.db.flush()

    def add_photo(self, user: User, room_id: uuid.UUID, path: str) -> Room:
        room = self.get_room(room_id)
        ensure_can_manage(self.db, user, room.property_id)
        validate_user_path("room-photos", path, user.id)
        room.photo_paths = [*room.photo_paths, path][-8:]
        self.db.flush()
        return room

    def remove_photo(self, user: User, room_id: uuid.UUID, path: str) -> Room:
        room = self.get_room(room_id)
        ensure_can_manage(self.db, user, room.property_id)
        room.photo_paths = [p for p in room.photo_paths if p != path]
        self.db.flush()
        return room

    # ---- views -------------------------------------------------------------------
    def bed_states(self, bed_ids: list[uuid.UUID], on: date | None = None) -> dict[uuid.UUID, dict]:
        """Today's state of each bed: occupied / reserved / available (+ occupant)."""
        on = on or timeutils.today()
        rows = self.db.scalars(
            select(BedAllocation).where(
                BedAllocation.bed_id.in_(bed_ids),
                BedAllocation.status.in_(BLOCKING_STATUSES),
                BedAllocation.end_date > on,
            ).order_by(BedAllocation.start_date)
        )
        states: dict[uuid.UUID, dict] = {}
        for a in rows:
            current = a.start_date <= on
            state = "occupied" if (a.status == "active" and current) else "reserved"
            if a.bed_id in states and states[a.bed_id]["occupancy"] == "occupied":
                continue
            if a.bed_id not in states or current:
                states[a.bed_id] = {
                    "occupancy": state,
                    "occupant_name": a.tenant.full_name if a.tenant else None,
                    "occupied_until": a.end_date.isoformat() if current else f"from {a.start_date.isoformat()}",
                }
        return states

    def summary(self, prop: Property) -> dict:
        beds = list(self.db.scalars(select(Bed).join(Room).where(Room.property_id == prop.id, Room.status != "inactive")))
        states = self.bed_states([b.id for b in beds])
        counts = {"occupied": 0, "reserved": 0, "available": 0, "maintenance": 0}
        for bed in beds:
            if bed.status == "maintenance" or bed.room.status == "maintenance":
                counts["maintenance"] += 1
            else:
                counts[states.get(bed.id, {}).get("occupancy", "available")] += 1
        total = len(beds)
        return {
            "total_beds": total,
            "occupied_beds": counts["occupied"],
            "reserved_beds": counts["reserved"],
            "available_beds": counts["available"],
            "maintenance_beds": counts["maintenance"],
            "occupancy_rate": round(counts["occupied"] * 100 / total, 1) if total else 0.0,
        }

    def tree(self, user: User, property_id: uuid.UUID) -> dict:
        prop = self.get(property_id)
        if user.role in ("owner", "manager"):
            ensure_can_manage(self.db, user, prop.id)
        elif user.role != "tenant":
            ensure_works_at(self.db, user, prop.id)
        show_names = user.role != "tenant"
        bed_ids = [bed.id for b in prop.buildings for f in b.floors for r in f.rooms for bed in r.beds]
        states = self.bed_states(bed_ids)
        data = {**self._prop_dict(prop), **self.summary(prop), "buildings": []}
        for b in prop.buildings:
            floors = []
            for f in b.floors:
                floors.append({"id": f.id, "floor_number": f.floor_number, "rooms": [self.room_dict(r, states, show_names) for r in f.rooms]})
            data["buildings"].append({"id": b.id, "name": b.name, "floors": floors})
        return data

    def room_dict(self, room: Room, states: dict | None = None, show_names: bool = False) -> dict:
        if states is None:
            states = self.bed_states([b.id for b in room.beds])
        beds = []
        for bed in room.beds:
            st = states.get(bed.id, {})
            occupancy = "maintenance" if bed.status == "maintenance" else st.get("occupancy", "available")
            beds.append({
                "id": bed.id, "bed_number": bed.bed_number, "status": bed.status, "occupancy": occupancy,
                "occupant_name": st.get("occupant_name") if show_names else None,
                "occupied_until": st.get("occupied_until"),
            })
        return {
            "id": room.id, "room_number": room.room_number, "room_type": room.room_type, "capacity": room.capacity,
            "monthly_rent": room.monthly_rent, "amenities": room.amenities or [], "description": room.description,
            "status": room.status, "label": room.label, "property_id": room.property_id, "building_id": room.building_id,
            "floor_id": room.floor_id, "photo_urls": [u for u in (file_url("room-photos", p) for p in room.photo_paths or []) if u],
            "photo_paths": room.photo_paths or [], "beds": beds,
        }

    def room_detail(self, user: User, room_id: uuid.UUID) -> dict:
        room = self.get_room(room_id)
        if user.role == "tenant" and (room.status != "active" or not room.property.is_active):
            raise NotFound("Room not found.")
        show_names = user.role in ("owner", "manager")
        data = self.room_dict(room, show_names=show_names)
        data.update(property=self._prop_dict(room.property), floor_number=room.floor.floor_number, building_name=room.building.name)
        return data

    # ---- helpers -----------------------------------------------------------------
    @staticmethod
    def _bed_label(i: int) -> str:
        letters = string.ascii_uppercase
        return letters[i] if i < 26 else f"{letters[i // 26 - 1]}{letters[i % 26]}"

    def _prop_dict(self, prop: Property) -> dict:
        return {
            "id": prop.id, "name": prop.name, "property_type": prop.property_type, "address": prop.address,
            "city": prop.city, "area": prop.area, "latitude": prop.latitude, "longitude": prop.longitude,
            "description": prop.description, "house_rules": prop.house_rules, "is_active": prop.is_active,
            "manager_id": prop.manager_id, "manager": prop.manager,
        }

    def _has_allocation_history(self, room_condition) -> bool:
        return bool(self.db.scalar(
            select(func.count(BedAllocation.id)).join(Bed, Bed.id == BedAllocation.bed_id).join(Room, Room.id == Bed.room_id).where(room_condition)
        ))

    def _bed_busy_now(self, bed_id: uuid.UUID) -> bool:
        today = timeutils.today()
        return bool(self.db.scalar(select(func.count(BedAllocation.id)).where(
            BedAllocation.bed_id == bed_id, BedAllocation.status == "active",
            BedAllocation.start_date <= today, BedAllocation.end_date > today,
        )))
