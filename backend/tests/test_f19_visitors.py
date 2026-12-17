"""Feature 19, Visitor Pre-Approval & Gate Log (Md Ashfaqul Awal)."""

from datetime import datetime

from app.core import timeutils
from tests.conftest import auth
from tests.test_f18_notifications import _live, _notes


def test_visitor_rules_and_gate_flow(client, users, prop, db):
    t, g, m = auth(users["tenant"]), auth(users["gate"]), auth(users["manager"])
    visit = {"visitor_name": "Rahim Uddin", "visitor_phone": "01700000000", "relation": "Brother", "visit_date": "2026-11-10", "expected_time": "16:00:00"}
    assert client.post("/api/visitors", json=visit, headers=t).status_code == 400  # no stay yet
    _live(db, users, prop)
    assert client.post("/api/visitors", json={**visit, "expected_time": "23:30:00"}, headers=t).status_code == 400  # outside hours
    r = client.post("/api/visitors", json=visit, headers=t)
    assert r.status_code == 201 and r.json()["status"] == "approved" and len(r.json()["pass_code"]) == 6
    v = r.json()
    assert client.post("/api/visitors", json={**visit, "overnight": True}, headers=t).status_code == 400  # overnight not allowed
    # gatekeeper sees today's list and finds the pass code
    gate_list = client.get("/api/gate/visitors", headers=g).json()
    assert [x["visitor_name"] for x in gate_list] == ["Rahim Uddin"] and gate_list[0]["room_label"].endswith("Bed A")
    assert client.post("/api/gate/lookup", json={"code": v["pass_code"].lower()}, headers=g).json()["id"] == v["id"]
    assert client.get("/api/gate/visitors", headers=t).status_code == 403
    timeutils.set_fake_now(datetime(2026, 11, 10, 8, 0))  # before visiting hours
    assert client.post(f"/api/gate/visitors/{v['id']}/check-in", headers=g).status_code == 409
    timeutils.set_fake_now(datetime(2026, 11, 10, 16, 5))
    log = client.post(f"/api/gate/visitors/{v['id']}/check-in", headers=g).json()
    assert log["visitor_name"] == "Rahim Uddin" and log["exit_at"] is None
    assert _notes(client, users["tenant"])[0]["type"] == "visitor.arrived"
    timeutils.set_fake_now(datetime(2026, 11, 10, 21, 40))  # leaves after 9 PM
    out = client.post(f"/api/gate/visitors/{v['id']}/check-out", headers=g).json()
    assert out["late_exit"] is True
    assert any(n["type"] == "visitor.late_exit" for n in _notes(client, users["manager"]))
    assert len(client.get("/api/visitor-logs?day=2026-11-10", headers=m).json()) == 1


def test_overnight_needs_manager_and_daily_limit(client, users, prop, db):
    t, m = auth(users["tenant"]), auth(users["manager"])
    _live(db, users, prop)
    client.put(f"/api/visiting-rules/{prop['id']}", json={"overnight_allowed": True, "overnight_requires_approval": True,
                                                         "max_visitors_per_day": 2, "max_overnight_per_month": 1}, headers=m)
    over = client.post("/api/visitors", json={"visitor_name": "Cousin Karim", "visit_date": "2026-11-12", "overnight": True}, headers=t).json()
    assert over["status"] == "pending"
    assert client.post("/api/visitors", json={"visitor_name": "Friend", "visit_date": "2026-11-13", "overnight": True}, headers=t).status_code == 409
    assert client.post(f"/api/visitors/{over['id']}/decision", json={"approve": False}, headers=m).status_code == 400
    assert client.post(f"/api/visitors/{over['id']}/decision", json={"approve": True, "note": "OK for one night"}, headers=m).json()["status"] == "approved"
    client.post("/api/visitors", json={"visitor_name": "A B", "visit_date": "2026-11-12"}, headers=t)
    assert client.post("/api/visitors", json={"visitor_name": "C D", "visit_date": "2026-11-12"}, headers=t).status_code == 409
    timeutils.set_fake_now(datetime(2026, 11, 14, 1, 0))
    assert client.post("/api/jobs/visitors.expire_passes/run", headers=auth(users["owner"])).json()["result"]["expired"] == 2
