"""Feature 20, Complaints & Rule Violations (Md Ashfaqul Awal)."""

from datetime import datetime

from app.core import timeutils
from tests.conftest import auth
from tests.test_f18_notifications import _live, _notes


def test_complaint_lifecycle_and_escalation(client, users, prop, db):
    t, m = auth(users["tenant"]), auth(users["manager"])
    _live(db, users, prop)
    c = client.post("/api/complaints", json={"category": "cleanliness", "subject": "Dirty corridor", "description": "Not cleaned for a week"}, headers=t).json()
    d = client.post("/api/complaints", json={"category": "facility", "subject": "Broken lift", "description": "Lift stuck on floor 2"}, headers=t).json()
    assert client.post(f"/api/complaints/{c['id']}/rate", json={"rating": 5}, headers=t).status_code == 409  # not resolved yet
    r = client.post(f"/api/complaints/{c['id']}/respond", json={"response": "Cleaner assigned daily now", "resolve": True}, headers=m).json()
    assert r["status"] == "resolved"
    assert client.post(f"/api/complaints/{c['id']}/rate", json={"rating": 4, "feedback": "Better"}, headers=t).json()["status"] == "closed"
    timeutils.set_fake_now(datetime(2026, 11, 14, 12, 0))
    assert client.post("/api/jobs/complaints.escalate/run", headers=auth(users["owner"])).json()["result"]["escalated"] == 1
    esc = client.get("/api/complaints?status=escalated", headers=m).json()
    assert [x["id"] for x in esc] == [d["id"]]
    assert any(n["type"] == "complaint.escalated" for n in _notes(client, users["owner"]))


def test_violations_escalate_from_warnings_to_fines(client, users, prop, db):
    m = auth(users["manager"])
    _live(db, users, prop)
    body = {"tenant_id": str(users["tenant"].id), "rule": "Quiet hours after 11 PM", "occurred_on": "2026-11-01"}
    v1 = client.post("/api/violations", json=body, headers=m).json()
    v2 = client.post("/api/violations", json={**body, "rule": "quiet hours after 11 pm"}, headers=m).json()
    assert (v1["action"], v1["warning_number"], v2["action"], v2["warning_number"]) == ("warning", 1, "warning", 2)
    assert client.get(f"/api/violations/preview?tenant_id={users['tenant'].id}&rule=Quiet hours after 11 PM", headers=m).json()["next_action"] == "fine"
    v3 = client.post("/api/violations", json=body, headers=m).json()
    assert v3["action"] == "fine" and v3["escalated_to_fine"] is True and v3["fine_amount"] == 500
    assert client.post("/api/violations", json={**body, "occurred_on": "2026-12-01"}, headers=m).status_code == 400
    assert client.post("/api/violations", json=body, headers=auth(users["manager2"])).status_code == 403
