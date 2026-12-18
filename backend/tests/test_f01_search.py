"""Feature 1, Room Search with Map & Real-Time Availability (Sahid Hasan Mitul)."""

from datetime import date

from tests.conftest import auth, bed_id, make_tenancy

START, END = "2026-12-01", "2027-03-01"


def test_search_excludes_booked_beds(client, users, prop, db):
    make_tenancy(db, users["tenant"], bed_id(prop, "102", 0), start=date(2026, 11, 1), end=date(2027, 1, 1))
    r = client.get(f"/api/search/rooms?start_date={START}&end_date={END}", headers=auth(users["tenant2"]))
    assert r.status_code == 200
    labels = {x["room_number"]: x for x in r.json()}
    assert "102" not in labels  # single room is taken in December
    assert labels["101"]["available_count"] == 2
    assert labels["201"]["property"]["latitude"] == 23.78
    # after the tenancy ends the single room appears again
    later = client.get("/api/search/rooms?start_date=2027-01-01&end_date=2027-03-01", headers=auth(users["tenant2"])).json()
    assert "102" in {x["room_number"] for x in later}


def test_search_filters(client, users, prop):
    base = f"/api/search/rooms?start_date={START}&end_date={END}"
    h = auth(users["tenant"])
    assert [x["room_number"] for x in client.get(base + "&max_price=5500", headers=h).json()] == ["201"]
    assert [x["room_number"] for x in client.get(base + "&amenities=ac", headers=h).json()] == ["101"]
    assert [x["room_number"] for x in client.get(base + "&room_type=single", headers=h).json()] == ["102"]
    assert [x["room_number"] for x in client.get(base + "&min_beds=3", headers=h).json()] == ["201"]
    assert client.get("/api/search/rooms?start_date=2026-01-01&end_date=2026-02-01", headers=h).status_code == 400
    assert client.get("/api/search/rooms?start_date=2026-12-10&end_date=2026-12-01", headers=h).status_code == 422
