"""Shared test fixtures.

Tests run in dev auth mode on an in-memory SQLite database by default.
Run them against PostgreSQL with: TEST_DATABASE_URL=postgresql+psycopg://... pytest

Fixtures import feature code inside the fixture, not at the top of this file, so
the suite runs at every stage of the project: each fixture is used only by tests
whose modules are already in the repository.
"""

import importlib.util
import logging
import os
import tempfile
from datetime import date, datetime
from decimal import Decimal

os.environ.update(
    {
        "DATABASE_URL": os.environ.get("TEST_DATABASE_URL", "sqlite://"),
        "ENVIRONMENT": "test",
        "AUTH_MODE": "dev",
        "ENABLE_SCHEDULER": "false",
        "STORAGE_BACKEND": "local",
        "LOCAL_STORAGE_DIR": tempfile.mkdtemp(prefix="nest-test-files-"),
        "PAYMENT_GATEWAY": "mock",
        "SUPABASE_URL": "",
        "SUPABASE_SECRET_KEY": "",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core import timeutils  # noqa: E402
from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

TODAY = date(2026, 11, 10)
logging.getLogger("httpx").setLevel(logging.WARNING)


@pytest.fixture(autouse=True)
def fresh_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    timeutils.set_fake_now(datetime(2026, 11, 10, 10, 0))
    yield
    timeutils.set_fake_now(None)


@pytest.fixture
def db():
    # Tip: after reading with this session, call db.commit() before the next API call;
    # with in-memory SQLite all sessions share one connection.
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def users(db):
    from app.models.user import Gatekeeper, MaintenanceStaff, Manager, Owner, Tenant

    people = {
        "owner": Owner(email="owner@nestdemo.com", full_name="Olivia Owner", organization_name="Nest Ltd"),
        "manager": Manager(email="manager@nestdemo.com", full_name="Mahin Manager", employee_code="M-1"),
        "manager2": Manager(email="manager2@nestdemo.com", full_name="Other Manager"),
        "tenant": Tenant(email="tenant@nestdemo.com", full_name="Tanvir Tenant", phone="01711000001"),
        "tenant2": Tenant(email="tenant2@nestdemo.com", full_name="Tasnia Tenant", phone="01711000002"),
        "tenant3": Tenant(email="tenant3@nestdemo.com", full_name="Tahmid Tenant", phone="01711000003"),
        "staff": MaintenanceStaff(email="staff@nestdemo.com", full_name="Selim Staff", specialty="plumbing"),
        "staff2": MaintenanceStaff(email="staff2@nestdemo.com", full_name="Sumi Staff", specialty="electrical"),
        "gate": Gatekeeper(email="gate@nestdemo.com", full_name="Gias Gate", shift="day"),
    }
    db.add_all(people.values())
    db.commit()
    db.expunge_all()  # detached copies: reading .id later never re-queries the database
    return people


def needs(module: str, feature: str):
    """Mark a test that checks two features working together. It is skipped until the
    other member's feature is uploaded, so members of one sprint can push in any order."""
    return pytest.mark.skipif(importlib.util.find_spec(module) is None, reason=f"runs once {feature} is uploaded")


def auth(user) -> dict:
    from app.core.security import create_dev_token

    return {"Authorization": f"Bearer {create_dev_token(user.id)}"}


@pytest.fixture
def h():
    return auth


@pytest.fixture
def prop(client, users, h):
    """A hostel managed by `manager`: building A, rooms 101 (2 beds), 102 (1 bed), 201 (3 beds)."""
    owner = users["owner"]
    r = client.post("/api/properties", json={
        "name": "Green Nest Hostel", "property_type": "hostel", "address": "12 Mohakhali", "city": "Dhaka",
        "latitude": 23.78, "longitude": 90.40, "house_rules": "No smoking\nQuiet hours after 11 PM",
    }, headers=h(owner))
    assert r.status_code == 201, r.text
    pid = r.json()["id"]
    assert client.put(f"/api/properties/{pid}/manager", json={"manager_id": str(users["manager"].id)}, headers=h(owner)).status_code == 200
    b = client.post(f"/api/properties/{pid}/buildings", json={"name": "A"}, headers=h(owner)).json()
    f1 = client.post(f"/api/buildings/{b['id']}/floors", json={"floor_number": 1}, headers=h(owner)).json()
    f2 = client.post(f"/api/buildings/{b['id']}/floors", json={"floor_number": 2}, headers=h(owner)).json()
    rooms = {}
    for floor, num, rtype, cap, rent, amen in [
        (f1, "101", "double", 2, 6000, ["wifi", "ac"]),
        (f1, "102", "single", 1, 9000, ["wifi", "attached_bath"]),
        (f2, "201", "triple", 3, 5000, ["wifi"]),
    ]:
        r = client.post(f"/api/floors/{floor['id']}/rooms", json={
            "room_number": num, "room_type": rtype, "capacity": cap, "monthly_rent": rent, "amenities": amen,
        }, headers=h(owner))
        assert r.status_code == 201, r.text
        rooms[num] = r.json()
    return {"id": pid, "building": b, "rooms": rooms}


def bed_id(prop, room="101", idx=0):
    return prop["rooms"][room]["beds"][idx]["id"]


def make_tenancy(db, tenant, bed, start=date(2026, 10, 1), end=date(2027, 4, 1), rent=6000, status="active"):
    """Directly create an allocation (as if booked and contract accepted)."""
    import uuid as _uuid

    from app.services.allocation_service import AllocationService

    alloc = AllocationService(db).reserve(_uuid.UUID(str(bed)), tenant.id, start, end, Decimal(str(rent)), source="manual", status=status)
    db.commit()
    return alloc
