"""Feature 7, Tenancy Contracts & Renewal (Alvi Bin Mobarok)."""

from datetime import date, datetime

from app.core import timeutils
from app.models.allocation import BedAllocation
from tests.conftest import auth, bed_id, make_tenancy


def _contract(client, users, prop, db, room="101", idx=0, rent=6000, start=date(2026, 11, 15), end=date(2027, 5, 15), tenant="tenant"):
    alloc = make_tenancy(db, users[tenant], bed_id(prop, room, idx), start=start, end=end, rent=rent, status="reserved")
    r = client.post("/api/contracts", json={"allocation_id": str(alloc.id), "extra_terms": "Cooking only in the shared kitchen"}, headers=auth(users["manager"]))
    assert r.status_code == 201, r.text
    return r.json(), alloc.id  # plain id: the ORM object would reload itself later


def _accept(client, users, contract, tenant="tenant"):
    r = client.post(f"/api/contracts/{contract['id']}/accept", json={"full_name": users[tenant].full_name}, headers=auth(users[tenant]))
    assert r.status_code == 200, r.text
    return r.json()


def test_contract_create_pdf_accept(client, users, prop, db):
    pending = client.get("/api/contracts/pending-allocations", headers=auth(users["manager"])).json()
    assert pending == []
    contract, alloc = _contract(client, users, prop, db)
    assert contract["status"] == "pending_acceptance" and contract["deposit_amount"] == 12000
    assert "House rule: No smoking" in contract["terms"] and "shared kitchen" in contract["terms"]
    pdf = client.get(contract["pdf_url"].replace("http://localhost:8000", ""))
    assert pdf.content.startswith(b"%PDF")
    wrong = client.post(f"/api/contracts/{contract['id']}/accept", json={"full_name": "Someone Else"}, headers=auth(users["tenant"]))
    assert wrong.status_code == 409
    assert client.post(f"/api/contracts/{contract['id']}/accept", json={"full_name": "x y"}, headers=auth(users["tenant2"])).status_code == 404
    accepted = _accept(client, users, contract)
    assert accepted["status"] == "active" and accepted["accepted_name"] == "Tanvir Tenant"
    db.expire_all()
    assert db.get(BedAllocation, alloc).status == "active"
    db.commit()  # end the test session's read transaction (in-memory SQLite shares one connection)
    assert client.post("/api/contracts", json={"allocation_id": str(alloc)}, headers=auth(users["manager"])).status_code == 409


def test_expiry_reminders_once_per_threshold(client, users, prop, db):
    contract, _ = _contract(client, users, prop, db, start=date(2026, 11, 15), end=date(2026, 12, 5))
    _accept(client, users, contract)
    assert client.get("/api/contracts?status=expiring", headers=auth(users["manager"])).json()[0]["id"] == contract["id"]
    run = lambda: client.post("/api/jobs/contracts.expiry_reminders/run", headers=auth(users["owner"])).json()["result"]["reminders"]  # noqa: E731
    assert run() == 1
    assert run() == 0  # not repeated the same day
    timeutils.set_fake_now(datetime(2026, 11, 29, 10, 0))
    assert run() == 1  # 7-day reminder


def test_renewal_extends_bed_and_contract(client, users, prop, db):
    contract, alloc = _contract(client, users, prop, db, end=date(2027, 1, 15))
    _accept(client, users, contract)
    h = auth(users["tenant"])
    r = client.post(f"/api/contracts/{contract['id']}/renewals", json={"proposed_end_date": "2027-06-15", "note": "Semester continues"}, headers=h)
    assert r.status_code == 201
    assert client.post(f"/api/contracts/{contract['id']}/renewals", json={"proposed_end_date": "2027-07-15"}, headers=h).status_code == 409
    d = client.post(f"/api/contracts/renewals/{r.json()['id']}/decision", json={"approve": True}, headers=auth(users["manager"]))
    assert d.status_code == 200 and d.json()["status"] == "approved"
    c = client.get(f"/api/contracts/{contract['id']}", headers=h).json()
    assert c["end_date"] == "2027-06-15" and c["version"] == 2
    db.expire_all()
    assert str(db.get(BedAllocation, alloc).end_date) == "2027-06-15"


def test_renewal_blocked_when_bed_taken_and_rent_change(client, users, prop, db):
    contract, _ = _contract(client, users, prop, db, end=date(2027, 1, 15))
    _accept(client, users, contract)
    make_tenancy(db, users["tenant2"], bed_id(prop, "101", 0), start=date(2027, 3, 1), end=date(2027, 8, 1), status="reserved")
    h = auth(users["tenant"])
    r = client.post(f"/api/contracts/{contract['id']}/renewals", json={"proposed_end_date": "2027-06-15"}, headers=h).json()
    blocked = client.post(f"/api/contracts/renewals/{r['id']}/decision", json={"approve": True}, headers=auth(users["manager"]))
    assert blocked.status_code == 409
    no_reason = client.post(f"/api/contracts/renewals/{r['id']}/decision", json={"approve": False}, headers=auth(users["manager"]))
    assert no_reason.status_code == 400
    assert client.post(f"/api/contracts/renewals/{r['id']}/decision", json={"approve": False, "reason": "Bed reserved"}, headers=auth(users["manager"])).json()["status"] == "rejected"
    r2 = client.post(f"/api/contracts/{contract['id']}/renewals", json={"proposed_end_date": "2027-03-01"}, headers=h).json()
    ok = client.post(f"/api/contracts/renewals/{r2['id']}/decision", json={"approve": True, "new_monthly_rent": 6500}, headers=auth(users["manager"]))
    assert ok.status_code == 200
    c = client.get(f"/api/contracts/{contract['id']}", headers=h).json()
    assert c["monthly_rent"] == 6500 and c["end_date"] == "2027-03-01"


def test_transfer_updates_contract(client, users, prop, db):
    contract, _ = _contract(client, users, prop, db, start=date(2026, 11, 1))
    _accept(client, users, contract)
    h = auth(users["tenant"])
    r = client.post("/api/transfers", json={"to_bed_id": bed_id(prop, "102"), "effective_date": "2026-11-20"}, headers=h)
    client.post(f"/api/transfers/{r.json()['id']}/approve", headers=auth(users["manager"]))
    c = client.get(f"/api/contracts/{contract['id']}", headers=h).json()
    assert "102" in c["bed_label"] and c["monthly_rent"] == 9000 and c["version"] == 2
