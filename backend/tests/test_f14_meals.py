"""Feature 14, Meal Plan Management (Aryan Ahmad Sharar)."""

from datetime import date

from tests.conftest import auth, bed_id, make_tenancy


def test_meal_plan_subscription_skips_and_kitchen_counts(client, users, prop, db):
    m, t = auth(users["manager"]), auth(users["tenant"])
    plan = client.post(
        "/api/meals/plans",
        json={
            "property_id": prop["id"],
            "name": "Full board",
            "meals_included": ["dinner", "lunch", "breakfast"],
            "monthly_fee": 4500,
            "skip_credit_per_meal": 50,
            "skip_cutoff_hours": 6,
            "max_skips_per_month": 2,
        },
        headers=m,
    ).json()
    assert plan["meals_included"] == ["breakfast", "lunch", "dinner"]
    assert (
        client.post(
            "/api/meals/subscribe", json={"plan_id": plan["id"], "start_date": "2026-11-10"}, headers=t
        ).status_code
        == 400
    )  # no stay
    make_tenancy(db, users["tenant"], bed_id(prop, "101", 0), start=date(2026, 10, 1))
    sub = client.post("/api/meals/subscribe", json={"plan_id": plan["id"], "start_date": "2026-11-10"}, headers=t)
    assert sub.status_code == 201
    sid = sub.json()["id"]
    assert (
        client.post(
            "/api/meals/subscribe", json={"plan_id": plan["id"], "start_date": "2026-11-11"}, headers=t
        ).status_code
        == 409
    )
    # 10:00 now: lunch today (13:00) closes 07:00 -> too late; dinner today (20:30) still open until 14:30
    assert (
        client.post(
            "/api/meals/skips",
            json={"subscription_id": sid, "meal_date": "2026-11-10", "meal_type": "lunch"},
            headers=t,
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/meals/skips",
            json={"subscription_id": sid, "meal_date": "2026-11-10", "meal_type": "dinner"},
            headers=t,
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/meals/skips",
            json={"subscription_id": sid, "meal_date": "2026-11-10", "meal_type": "dinner"},
            headers=t,
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/meals/skips",
            json={"subscription_id": sid, "meal_date": "2026-11-12", "meal_type": "lunch"},
            headers=t,
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/meals/skips",
            json={"subscription_id": sid, "meal_date": "2026-11-13", "meal_type": "lunch"},
            headers=t,
        ).status_code
        == 409
    )  # limit 2
    counts = {
        c["meal_type"]: c
        for c in client.get(f"/api/meals/counts?property_id={prop['id']}&day=2026-11-10", headers=m).json()
    }
    assert (
        counts["dinner"]["subscribed"] == 1
        and counts["dinner"]["to_prepare"] == 0
        and counts["lunch"]["to_prepare"] == 1
    )


def _plan(client, users, prop):
    response = client.post(
        "/api/meals/plans",
        headers=auth(users["manager"]),
        json={
            "property_id": prop["id"],
            "name": "Two meals",
            "meals_included": ["breakfast", "dinner"],
            "monthly_fee": 3000,
            "skip_credit_per_meal": 40,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_prorated_meals_and_extras_use_the_charge_registry(client, users, prop, db):
    from app.core.registry import collect_charges

    plan = _plan(client, users, prop)
    make_tenancy(db, users["tenant"], bed_id(prop))
    tenant, manager = auth(users["tenant"]), auth(users["manager"])
    sub = client.post(
        "/api/meals/subscribe",
        headers=tenant,
        json={
            "plan_id": plan["id"],
            "start_date": "2026-11-10",
        },
    ).json()
    extra = {"subscription_id": sub["id"], "description": "Guest dinner", "amount": 130, "meal_date": "2026-11-10"}
    assert client.post("/api/meals/extras", headers=auth(users["manager2"]), json=extra).status_code == 403
    assert client.post("/api/meals/extras", headers=tenant, json=extra).status_code == 403
    assert (
        client.post("/api/meals/extras", headers=manager, json={**extra, "meal_date": "2026-11-09"}).status_code == 400
    )
    assert client.post("/api/meals/extras", headers=manager, json=extra).status_code == 201
    skip = {"subscription_id": sub["id"], "meal_date": "2026-11-15", "meal_type": "dinner"}
    assert client.post("/api/meals/skips", headers=tenant, json=skip).status_code == 201
    # Changing new subscribers' rates must not reprice past subscriptions.
    assert (
        client.patch(f"/api/meals/plans/{plan['id']}", headers=manager, json={"monthly_fee": 5000}).status_code == 200
    )
    charges = collect_charges(db, users["tenant"].id, date(2026, 11, 1), date(2026, 12, 1))
    assert {line.source_type: line.amount for line in charges} == {"meal_subscription": 2060, "extra_meal": 130}
    db.commit()
    assert sum(line["amount"] for line in client.get("/api/meals/charges", headers=tenant).json()) == 2190
    assert client.get("/api/meals/charges", headers=auth(users["tenant2"])).json() == []


def test_tenant_stay_dates_cancellation_and_skip_ownership(client, users, prop, db):
    plan = _plan(client, users, prop)
    tenant, other = auth(users["tenant"]), auth(users["tenant2"])
    assert client.get("/api/meals/plans", headers=tenant).json() == []
    assert client.get("/api/meals/plans", headers=auth(users["gate"])).status_code == 403
    assert (
        client.patch(
            f"/api/meals/plans/{plan['id']}", headers=auth(users["manager"]), json={"meals_included": []}
        ).status_code
        == 422
    )
    make_tenancy(db, users["tenant"], bed_id(prop), start=date(2026, 11, 12), end=date(2026, 12, 10))
    body = {"plan_id": plan["id"], "start_date": "2026-11-10"}
    assert client.post("/api/meals/subscribe", headers=tenant, json=body).status_code == 400
    body["start_date"] = "2026-11-12"
    sub = client.post("/api/meals/subscribe", headers=tenant, json=body).json()
    assert sub["status"] == "scheduled"
    skip = {"subscription_id": sub["id"], "meal_date": "2026-12-01", "meal_type": "breakfast"}
    assert client.post("/api/meals/skips", headers=tenant, json={**skip, "meal_type": "lunch"}).status_code == 400
    assert client.post("/api/meals/skips", headers=tenant, json={**skip, "meal_date": "2026-12-10"}).status_code == 400
    row = client.post("/api/meals/skips", headers=tenant, json=skip).json()
    assert row["can_undo"]
    assert client.delete(f"/api/meals/skips/{row['id']}", headers=other).status_code == 404
    assert client.get("/api/meals/skips?month=2026-12-01", headers=tenant).json() == [row]
    assert client.post(f"/api/meals/subscriptions/{sub['id']}/cancel", headers=tenant, json={}).status_code == 200
    assert client.get("/api/meals/skips?month=2026-12-01", headers=tenant).json() == []
    assert client.get("/api/meals/subscription", headers=tenant).json() is None
    assert client.post("/api/meals/subscribe", headers=tenant, json=body).status_code == 201
