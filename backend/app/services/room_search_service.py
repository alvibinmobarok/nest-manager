"""Feature 1 - Room Search with Map & Real-Time Availability (Sahid Hasan Mitul).

Tenants search by date range, type, price and amenities. A bed is shown only if no
reserved or active allocation overlaps the requested dates, so rooms that are already
booked for those dates never appear. Results carry map coordinates for the Leaflet map.
Live refresh: every allocation change broadcasts "availability/changed" (Supabase
Realtime); the search page re-runs the search when it hears it.
"""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import timeutils
from app.core.errors import BadRequest
from app.core.storage import file_url
from app.models.property import Bed, Property, Room
from app.schemas.search import SearchCriteria
from app.services.allocation_service import AllocationService


class RoomSearchService:
    def __init__(self, db: Session):
        self.db = db
        self.allocations = AllocationService(db)

    def exclude_reserved(self, beds: list[Bed], start: date, end: date) -> list[Bed]:
        """Drop beds that are reserved/occupied for any day in [start, end)."""
        busy = self.allocations.busy_bed_ids(start, end, [b.id for b in beds])
        return [b for b in beds if b.id not in busy and b.status == "available"]

    def search(self, criteria: SearchCriteria) -> list[dict]:
        if criteria.start_date < timeutils.today():
            raise BadRequest("The start date cannot be in the past.")
        stmt = (
            select(Room)
            .join(Property, Property.id == Room.property_id)
            .where(Room.status == "active", Property.is_active.is_(True))
        )
        if criteria.property_id:
            stmt = stmt.where(Room.property_id == criteria.property_id)
        if criteria.city:
            stmt = stmt.where(func.lower(Property.city) == criteria.city.strip().lower())
        if criteria.room_type:
            stmt = stmt.where(Room.room_type == criteria.room_type)
        if criteria.min_price is not None:
            stmt = stmt.where(Room.monthly_rent >= criteria.min_price)
        if criteria.max_price is not None:
            stmt = stmt.where(Room.monthly_rent <= criteria.max_price)
        rooms = list(self.db.scalars(stmt))

        wanted = {a.strip().lower() for a in criteria.amenities if a.strip()}
        if wanted:
            rooms = [r for r in rooms if wanted.issubset({a.lower() for a in (r.amenities or [])})]

        all_beds = [b for r in rooms for b in r.beds]
        busy = self.allocations.busy_bed_ids(criteria.start_date, criteria.end_date, [b.id for b in all_beds])

        results = []
        for room in rooms:
            free = [b for b in room.beds if b.status == "available" and b.id not in busy]
            if len(free) < criteria.min_beds:
                continue
            prop = room.property
            results.append({
                "room_id": room.id, "room_number": room.room_number, "room_type": room.room_type, "label": room.label,
                "monthly_rent": room.monthly_rent, "amenities": room.amenities or [], "capacity": room.capacity,
                "available_count": len(free), "available_beds": [{"id": b.id, "bed_number": b.bed_number} for b in free],
                "photo_url": file_url("room-photos", room.photo_paths[0]) if room.photo_paths else None,
                "property": {
                    "id": prop.id, "name": prop.name, "address": prop.address, "city": prop.city, "area": prop.area,
                    "latitude": prop.latitude, "longitude": prop.longitude,
                },
            })
        if criteria.sort == "price_desc":
            results.sort(key=lambda r: (-r["monthly_rent"], r["label"]))
        elif criteria.sort == "most_beds":
            results.sort(key=lambda r: (-r["available_count"], r["monthly_rent"]))
        else:
            results.sort(key=lambda r: (r["monthly_rent"], r["label"]))
        return results

    def cities(self) -> list[str]:
        return sorted(set(self.db.scalars(select(Property.city).where(Property.is_active.is_(True)))))
