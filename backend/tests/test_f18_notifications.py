"""Feature 18, Real-Time Notifications (Md Ashfaqul Awal)."""

import uuid
from datetime import date

from app.core import events
from tests.conftest import auth, bed_id, make_tenancy


def _live(db, users, prop, who="tenant", room="101", idx=0):
    return make_tenancy(db, users[who], bed_id(prop, room, idx), start=date(2026, 10, 1), end=date(2027, 4, 1))


def _notes(client, user):
    return client.get("/api/notifications", headers=auth(user)).json()


def test_events_become_notifications_for_the_right_people(client, users, prop, db):
    events.announce(db, "request.submitted", title="New request", message="A tenant sent a request.",
                    audience={"roles": ["manager"], "property_id": uuid.UUID(prop["id"])}, link="/requests", actor_id=users["tenant"].id)
    events.announce(db, "request.approved", title="Request approved", message="Your request was approved.",
                    recipients=[users["tenant"].id], priority="high", link="/requests", actor_id=users["manager"].id)
    db.commit()
    mgr = _notes(client, users["manager"])
    assert [n["type"] for n in mgr] == ["request.submitted"]
    assert _notes(client, users["manager2"]) == []  # manages another property
    t = _notes(client, users["tenant"])
    assert [n["type"] for n in t] == ["request.approved"]  # the actor of the first event is not told about it
    assert t[0]["priority"] == "high" and t[0]["link"] == "/requests"
    assert client.get("/api/notifications/unread-count", headers=auth(users["tenant"])).json()["unread"] == 1
    client.post(f"/api/notifications/{t[0]['id']}/read", headers=auth(users["tenant"]))
    assert client.get("/api/notifications/unread-count", headers=auth(users["tenant"])).json()["unread"] == 0
    assert client.post(f"/api/notifications/{t[0]['id']}/read", headers=auth(users["tenant2"])).status_code == 404
    assert client.post("/api/notifications/read-all", headers=auth(users["manager"])).json()["marked"] == 1


def test_dedupe_key_prevents_duplicate_reminders(client, users, prop, db):
    from app.core import events

    for _ in range(3):
        events.announce(db, "test.reminder", title="Rent due", message="Pay soon", recipients=[users["tenant"].id], dedupe_key="due-x")
    db.commit()
    assert len(_notes(client, users["tenant"])) == 1


def test_manager_audience_falls_back_to_owner(client, users, prop, db):
    client.put(f"/api/properties/{prop['id']}/manager", json={"manager_id": None}, headers=auth(users["owner"]))
    events.announce(db, "request.submitted", title="New request", message="A tenant sent a request.",
                    audience={"roles": ["manager"], "property_id": uuid.UUID(prop["id"])}, actor_id=users["tenant"].id)
    db.commit()
    assert [n["type"] for n in _notes(client, users["owner"])] == ["request.submitted"]
