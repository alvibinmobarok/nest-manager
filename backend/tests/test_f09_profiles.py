"""Feature 9, Tenant Profiles & Documents (Alvi Bin Mobarok)."""



from tests.conftest import auth


def _upload(client, user, name="nid.png", bucket="tenant-documents"):
    r = client.post(f"/api/files/upload?bucket={bucket}", files={"file": (name, b"\x89PNG data", "image/png")}, headers=auth(user))
    assert r.status_code == 200, r.text
    return r.json()


def test_profile_validation_and_completeness(client, users):
    h = auth(users["tenant"])
    assert client.put("/api/tenant-profile", json={"phone": "12345"}, headers=h).status_code == 422
    assert client.put("/api/tenant-profile", json={"nid_number": "12AB"}, headers=h).status_code == 422
    r = client.put("/api/tenant-profile", json={
        "phone": "01712345678", "guardian_name": "Abdul Karim", "guardian_contact": "01812345678",
        "emergency_contact": "01912345678", "nid_number": "1234567890", "date_of_birth": "2003-05-01",
        "permanent_address": "Rajshahi", "institution": "BRAC University",
    }, headers=h)
    assert r.status_code == 200
    assert r.json()["completeness"] == 88 and r.json()["missing"] == ["Verified ID document"]


def test_documents_verify_and_reject(client, users):
    h = auth(users["tenant"])
    up = _upload(client, users["tenant"])
    r = client.post("/api/tenant-profile/documents", json={"document_type": "nid", "path": up["path"], "file_name": "nid.png"}, headers=h)
    assert r.status_code == 201 and r.json()["status"] == "pending"
    doc_id = r.json()["id"]
    # someone else's file path is refused
    other = _upload(client, users["tenant2"])
    bad = client.post("/api/tenant-profile/documents", json={"document_type": "nid", "path": other["path"], "file_name": "x.png"}, headers=h)
    assert bad.status_code == 400
    listing = client.get("/api/tenants?verification=pending", headers=auth(users["manager"])).json()
    assert [t["full_name"] for t in listing] == ["Tanvir Tenant"]
    assert client.post(f"/api/tenant-documents/{doc_id}/verify", headers=auth(users["manager"])).json()["status"] == "verified"
    assert client.get("/api/tenant-profile", headers=h).json()["verified"] is True
    assert client.delete(f"/api/tenant-profile/documents/{doc_id}", headers=h).status_code == 409
    up2 = _upload(client, users["tenant"], "photo.png")
    d2 = client.post("/api/tenant-profile/documents", json={"document_type": "photo", "path": up2["path"], "file_name": "photo.png"}, headers=h).json()
    rej = client.post(f"/api/tenant-documents/{d2['id']}/reject", json={"reason": "Photo is blurry"}, headers=auth(users["manager"]))
    assert rej.json()["status"] == "rejected" and rej.json()["rejection_reason"] == "Photo is blurry"
    url = client.get(f"/api/tenant-documents/{doc_id}/url", headers=auth(users["manager"])).json()["url"]
    assert client.get(url.replace("http://localhost:8000", "")).status_code == 200
    assert client.get(f"/api/tenant-documents/{doc_id}/url", headers=auth(users["tenant2"])).status_code == 404
