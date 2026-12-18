"""Feature 5, Room Transfer (Sahid Hasan Mitul)."""



from app.models.allocation import BedAllocation
from tests.conftest import auth, bed_id, make_tenancy


def test_transfer_splits_stay_and_adjusts_rent(client, users, prop, db):
    alloc = make_tenancy(db, users["tenant"], bed_id(prop, "201", 0), rent=5000)
    original_end = str(alloc.end_date)
    h = auth(users["tenant"])
    opts = client.get("/api/transfers/options?effective_date=2026-11-20", headers=h).json()
    single = next(o for o in opts if "102" in o["label"])
    assert single["rent_difference"] == 4000
    r = client.post("/api/transfers", json={"to_bed_id": single["bed_id"], "effective_date": "2026-11-20", "reason": "Need privacy"}, headers=h)
    assert r.status_code == 201
    assert client.post("/api/transfers", json={"to_bed_id": single["bed_id"], "effective_date": "2026-11-20"}, headers=h).status_code == 409
    tid = r.json()["id"]
    r = client.post(f"/api/transfers/{tid}/approve", headers=auth(users["manager"]))
    assert r.status_code == 200 and r.json()["status"] == "approved"
    db.expire_all()
    rows = sorted(db.query(BedAllocation).all(), key=lambda a: a.start_date)
    assert str(rows[0].end_date) == "2026-11-20" and rows[0].status == "active"
    assert str(rows[1].start_date) == "2026-11-20" and rows[1].monthly_rent == 9000 and str(rows[1].end_date) == original_end


def test_transfer_validation_and_reject(client, users, prop, db):
    h = auth(users["tenant"])
    assert client.post("/api/transfers", json={"to_bed_id": bed_id(prop, "102"), "effective_date": "2026-11-20"}, headers=h).status_code == 400
    make_tenancy(db, users["tenant"], bed_id(prop, "201", 0))
    make_tenancy(db, users["tenant2"], bed_id(prop, "102", 0))
    assert client.post("/api/transfers", json={"to_bed_id": bed_id(prop, "102"), "effective_date": "2026-11-20"}, headers=h).status_code == 409
    r = client.post("/api/transfers", json={"to_bed_id": bed_id(prop, "101"), "effective_date": "2026-11-20"}, headers=h)
    t = client.post(f"/api/transfers/{r.json()['id']}/reject", json={"reason": "Room reserved for staff"}, headers=auth(users["manager"]))
    assert t.json()["status"] == "rejected"
