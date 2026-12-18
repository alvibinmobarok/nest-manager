"""Feature 10, Room Asset & Inventory (Alvi Bin Mobarok)."""



from tests.conftest import auth


def test_assets_inventory(client, users, prop):
    room = prop["rooms"]["101"]["id"]
    m = auth(users["manager"])
    bed = client.post(f"/api/rooms/{room}/assets", json={"name": "Bed frame", "quantity": 2, "unit_cost": 4000}, headers=m).json()
    fan = client.post(f"/api/rooms/{room}/assets", json={"name": "Ceiling fan", "category": "appliance", "unit_cost": 2500}, headers=m).json()
    assert client.post(f"/api/assets/{bed['id']}/adjust", json={"delta": -3}, headers=m).status_code == 400
    assert client.post(f"/api/assets/{bed['id']}/adjust", json={"delta": 1}, headers=m).json()["quantity"] == 3
    client.patch(f"/api/assets/{fan['id']}", json={"condition": "damaged", "notes": "Wobbles"}, headers=m)
    s = client.get(f"/api/assets/summary?property_id={prop['id']}", headers=m).json()
    assert s["total_items"] == 4 and s["by_condition"]["damaged"] == 1 and s["estimated_loss"] == 2500
    assert client.get(f"/api/assets?room_id={room}", headers=auth(users["tenant"])).status_code == 403
    assert client.post(f"/api/rooms/{room}/assets", json={"name": "Chair"}, headers=auth(users["manager2"])).status_code == 403
