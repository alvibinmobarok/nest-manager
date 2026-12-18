"""Feature 4, Property & Room Management (Sahid Hasan Mitul)."""



from tests.conftest import auth, bed_id, make_tenancy


def test_property_tree_and_summary(client, users, prop, db):
    make_tenancy(db, users["tenant"], bed_id(prop, "101", 0))
    tree = client.get(f"/api/properties/{prop['id']}", headers=auth(users["manager"])).json()
    assert tree["total_beds"] == 6 and tree["occupied_beds"] == 1 and tree["available_beds"] == 5
    room101 = tree["buildings"][0]["floors"][0]["rooms"][0]
    assert room101["beds"][0]["occupancy"] == "occupied" and room101["beds"][0]["occupant_name"] == "Tanvir Tenant"
    # tenants see the room but not who lives there
    detail = client.get(f"/api/rooms/{room101['id']}", headers=auth(users["tenant2"])).json()
    assert detail["beds"][0]["occupancy"] == "occupied" and detail["beds"][0]["occupant_name"] is None


def test_property_permissions(client, users, prop):
    assert client.patch(f"/api/properties/{prop['id']}", json={"name": "Hijack"}, headers=auth(users["manager2"])).status_code == 403
    assert client.patch(f"/api/properties/{prop['id']}", json={"name": "Green Nest"}, headers=auth(users["manager"])).status_code == 200
    body = {"name": "Other", "address": "Somewhere 1"}
    assert client.post("/api/properties", json=body, headers=auth(users["manager"])).status_code == 403
    assert client.post("/api/properties", json=body, headers=auth(users["tenant"])).status_code == 403
    listed = client.get("/api/properties", headers=auth(users["manager2"])).json()
    assert listed == []


def test_rooms_beds_and_deletion_rules(client, users, prop, db):
    room = prop["rooms"]["201"]
    r = client.post(f"/api/rooms/{room['id']}/beds", json={}, headers=auth(users["manager"]))
    assert r.status_code == 201 and r.json()["bed_number"] == "D"
    dup = client.post(f"/api/floors/{room['floor_id']}/rooms", json={"room_number": "201", "monthly_rent": 1000}, headers=auth(users["manager"]))
    assert dup.status_code == 409
    make_tenancy(db, users["tenant"], bed_id(prop, "201", 0))
    assert client.delete(f"/api/rooms/{room['id']}", headers=auth(users["manager"])).status_code == 409
    assert client.patch(f"/api/beds/{bed_id(prop, '201', 0)}", json={"status": "maintenance"}, headers=auth(users["manager"])).status_code == 409
    assert client.patch(f"/api/beds/{bed_id(prop, '201', 1)}", json={"status": "maintenance"}, headers=auth(users["manager"])).status_code == 200
    r = client.patch(f"/api/rooms/{room['id']}", json={"monthly_rent": 5500, "amenities": ["wifi", "ac", "wifi"]}, headers=auth(users["manager"]))
    assert r.json()["monthly_rent"] == 5500 and r.json()["amenities"] == ["ac", "wifi"]
