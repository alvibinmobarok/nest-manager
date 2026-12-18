"""Demo properties, rooms, beds and current tenancies (feature 4 - Sahid Hasan Mitul)."""

from datetime import timedelta
from decimal import Decimal

from app.core import timeutils
from app.models.property import Bed, Building, Floor, Property, Room
from app.services.allocation_service import AllocationService

ORDER = 10

PROPERTIES = [
    {
        "key": "green", "name": "Green Nest Hostel", "property_type": "hostel", "address": "House 12, Road 5, Mohakhali DOHS",
        "city": "Dhaka", "area": "Mohakhali", "latitude": 23.7806, "longitude": 90.3984, "manager": "manager",
        "description": "Student hostel 5 minutes from BRAC University's Merul Badda campus shuttle.",
        "house_rules": "No smoking inside the building\nQuiet hours after 11 PM\nVisitors only during visiting hours\nKeep shared kitchen clean",
        "buildings": {"A": {1: [("101", "double", 2, 6000, ["wifi", "ac", "study_table"]), ("102", "single", 1, 9000, ["wifi", "ac", "attached_bath"]),
                                 ("103", "triple", 3, 4500, ["wifi", "study_table"])],
                             2: [("201", "double", 2, 6000, ["wifi", "ac", "balcony"]), ("202", "dormitory", 4, 3500, ["wifi"])],
                             3: [("301", "single", 1, 9500, ["wifi", "ac", "attached_bath", "balcony"])]}},
    },
    {
        "key": "lake", "name": "Lakeview Apartments", "property_type": "apartment", "address": "Road 27, Dhanmondi",
        "city": "Dhaka", "area": "Dhanmondi", "latitude": 23.7461, "longitude": 90.3742, "manager": "manager2",
        "description": "Furnished studios and family flats near Dhanmondi Lake.",
        "house_rules": "No pets\nGenerator use limited to lifts and common lights during outages",
        "buildings": {"Tower 1": {1: [("1A", "studio", 1, 15000, ["wifi", "ac", "kitchen", "lift", "generator"]), ("1B", "apartment", 1, 22000, ["wifi", "ac", "kitchen", "parking", "lift"])],
                                   2: [("2A", "studio", 1, 15500, ["wifi", "ac", "kitchen", "lift", "generator"])]}},
    },
    {
        "key": "hill", "name": "Hillside Student Hostel", "property_type": "hostel", "address": "Nasirabad Housing Society",
        "city": "Chattogram", "area": "Nasirabad", "latitude": 22.3690, "longitude": 91.8212, "manager": None,
        "description": "Quiet hostel for university students in Chattogram.",
        "house_rules": "Main gate closes at 11 PM",
        "buildings": {"Main": {1: [("G1", "double", 2, 4000, ["wifi"]), ("G2", "triple", 3, 3200, ["wifi"])]}},
    },
]

# (tenant key, property key, room, bed index, months ago it started, start day, months long)
TENANCIES = [
    ("tanvir", "green", "101", 0, 3, 1, 10),
    ("sadia", "green", "101", 1, 2, 16, 9),
    ("arif", "green", "103", 0, 3, 1, 10),
    ("mitu", "green", "202", 0, 1, 1, None),  # ends in a few weeks -> shows as an upcoming vacancy
    ("rakib", "lake", "1A", 0, 3, 1, 12),
]


def add_months(d, n: int):
    month0 = d.month - 1 + n
    return d.replace(year=d.year + month0 // 12, month=month0 % 12 + 1, day=1)




def run(db, ctx) -> None:
    base = timeutils.month_start(timeutils.today())  # fixed once: later seeds move the clock around

    def _months_ago(n: int):
        return add_months(base, -n)

    users = ctx["users"]
    owner = users["owner"]
    props, rooms = {}, {}
    for spec in PROPERTIES:
        prop = Property(name=spec["name"], property_type=spec["property_type"], address=spec["address"], city=spec["city"],
                        area=spec["area"], latitude=spec["latitude"], longitude=spec["longitude"], description=spec["description"],
                        house_rules=spec["house_rules"], owner_id=owner.id,
                        manager_id=users[spec["manager"]].id if spec["manager"] else None)
        db.add(prop)
        db.flush()
        for bname, floors in spec["buildings"].items():
            building = Building(property_id=prop.id, name=bname)
            db.add(building)
            db.flush()
            for number, room_specs in floors.items():
                floor = Floor(building_id=building.id, floor_number=number)
                db.add(floor)
                db.flush()
                for rnum, rtype, cap, rent, amen in room_specs:
                    room = Room(floor_id=floor.id, building_id=building.id, property_id=prop.id, room_number=rnum, room_type=rtype,
                                capacity=cap, monthly_rent=Decimal(rent), amenities=sorted(amen), photo_paths=[])
                    room.beds = [Bed(bed_number="ABCDEFGH"[i]) for i in range(cap)]
                    db.add(room)
                    rooms[(spec["key"], rnum)] = room
        props[spec["key"]] = prop
    db.flush()
    for key in ("plumber", "electrician", "gate"):
        users[key].work_property_id = props["green"].id if key != "electrician" else None

    allocations = AllocationService(db)
    tenancies = {}
    today = timeutils.today()
    for tenant, pkey, rnum, idx, ago, day, months in TENANCIES:
        start = _months_ago(ago).replace(day=day)
        end = (today + timedelta(days=18)) if months is None else add_months(_months_ago(ago), months)
        room = rooms[(pkey, rnum)]
        timeutils.set_fake_now(timeutils.local_datetime(start, timeutils.local_now().time()))
        alloc = allocations.reserve(room.beds[idx].id, users[tenant].id, start, end, room.monthly_rent, source="manual", status="active")
        tenancies[tenant] = alloc
    timeutils.set_fake_now(None)
    ctx.update(properties=props, rooms=rooms, tenancies=tenancies, months_ago=_months_ago, add_months=add_months)
