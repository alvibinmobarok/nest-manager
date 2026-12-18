"""Foundation, shared occupancy record (Sahid Hasan Mitul): bed allocations and their scheduled clean-up."""

from datetime import date
from decimal import Decimal

import pytest

from app.core.config import settings
from tests.conftest import auth, make_tenancy


@pytest.fixture
def bed(db):
    """One property with one room and two beds, made directly with the models."""
    from app.models.property import Bed, Building, Floor, Property, Room

    prop = Property(name="Test Hostel", address="1 Road", city="Dhaka")
    db.add(prop)
    db.flush()
    building = Building(property_id=prop.id, name="A")
    db.add(building)
    db.flush()
    floor = Floor(building_id=building.id, floor_number=1)
    db.add(floor)
    db.flush()
    room = Room(floor_id=floor.id, building_id=building.id, property_id=prop.id, room_number="101", monthly_rent=Decimal("6000"), amenities=[], photo_paths=[])
    room.beds = [Bed(bed_number="A"), Bed(bed_number="B")]
    db.add(room)
    db.commit()
    return room.beds[0].id


def test_overlapping_stays_on_one_bed_are_refused(db, users, bed):
    from app.core.errors import Conflict

    make_tenancy(db, users["tenant"], bed, start=date(2026, 12, 1), end=date(2027, 3, 1))
    with pytest.raises(Conflict):
        make_tenancy(db, users["tenant2"], bed, start=date(2027, 2, 1), end=date(2027, 6, 1))
    db.rollback()
    # back-to-back stays are fine: the end date is the next tenant's first night
    make_tenancy(db, users["tenant2"], bed, start=date(2027, 3, 1), end=date(2027, 6, 1))


def test_finished_stays_are_closed_by_the_job(client, db, users, bed):
    from app.models.allocation import BedAllocation

    old = make_tenancy(db, users["tenant"], bed, start=date(2026, 5, 1), end=date(2026, 11, 1))
    r = client.post("/api/jobs/allocations.close_finished/run", headers={"X-Cron-Secret": settings.cron_secret})
    assert r.status_code == 200
    db.expire_all()
    assert db.get(BedAllocation, old.id).status == "ended"


def test_jobs_listed_and_cron_secret(client, users):
    jobs = client.get("/api/jobs", headers=auth(users["owner"])).json()
    assert any(j["name"] == "allocations.close_finished" for j in jobs)
    r = client.post("/api/jobs/allocations.close_finished/run", headers={"X-Cron-Secret": "wrong"})
    assert r.status_code == 401
    r = client.post("/api/jobs/allocations.close_finished/run", headers={"X-Cron-Secret": "change-me-cron-secret"})
    assert r.status_code == 200
    assert client.post("/api/jobs/allocations.close_finished/run", headers=auth(users["manager"])).status_code == 403
