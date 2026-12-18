"""Foundation, accounts (Alvi Bin Mobarok): sign-in, roles, staff accounts, file uploads, Supabase tokens."""

import tempfile

import pytest

from tests.conftest import auth


def test_auth_config(client):
    cfg = client.get("/api/auth/config").json()
    assert cfg["auth_mode"] == "dev" and cfg["storage_backend"] == "local"


def test_dev_login_and_me(client, users):
    r = client.post("/api/auth/dev/login", json={"email": "tenant@nestdemo.com"})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["role"] == "tenant" and me["full_name"] == "Tanvir Tenant"


def test_requires_login(client, users):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_dev_register_creates_tenant(client):
    r = client.post("/api/auth/dev/register", json={"email": "new@nestdemo.com", "full_name": "New Person"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "tenant"
    assert client.post("/api/auth/dev/register", json={"email": "new@nestdemo.com", "full_name": "Again"}).status_code == 409


def test_update_contact(client, users):
    r = client.patch("/api/auth/me", json={"phone": "01800000000"}, headers=auth(users["tenant"]))
    assert r.json()["phone"] == "01800000000"


def test_staff_creation_rules(client, users):
    body = {"email": "g2@nestdemo.com", "full_name": "Gate Two", "role": "gatekeeper", "shift": "night"}
    r = client.post("/api/users/staff", json=body, headers=auth(users["manager"]))
    assert r.status_code == 201 and r.json()["shift"] == "night"
    mgr = {"email": "m3@nestdemo.com", "full_name": "Manager Three", "role": "manager"}
    assert client.post("/api/users/staff", json=mgr, headers=auth(users["manager"])).status_code == 403
    assert client.post("/api/users/staff", json=mgr, headers=auth(users["owner"])).status_code == 201
    assert client.post("/api/users/staff", json=body, headers=auth(users["tenant"])).status_code == 403


def test_deactivated_user_blocked(client, users):
    r = client.patch(f"/api/users/{users['tenant3'].id}", json={"is_active": False}, headers=auth(users["owner"]))
    assert r.status_code == 200
    assert client.get("/api/auth/me", headers=auth(users["tenant3"])).status_code == 403


def test_local_upload_and_signed_download(client, users):
    files = {"file": ("nid card.png", b"\x89PNG fake", "image/png")}
    r = client.post("/api/files/upload?bucket=tenant-documents", files=files, headers=auth(users["tenant"]))
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["path"].startswith(str(users["tenant"].id))
    url = data["url"].replace("http://localhost:8000", "")
    assert client.get(url).content == b"\x89PNG fake"
    assert client.get(url.replace("sig=", "sig=x")).status_code == 403
    bad = {"file": ("a.exe", b"MZ", "application/x-msdownload")}
    assert client.post("/api/files/upload?bucket=tenant-documents", files=bad, headers=auth(users["tenant"])).status_code == 400


def test_nobody_can_reach_another_users_file_with_dot_dot(client, users):
    files = {"file": ("nid.png", b"\x89PNG theirs", "image/png")}
    theirs = client.post("/api/files/upload?bucket=tenant-documents", files=files, headers=auth(users["tenant"])).json()["path"]
    me, h = users["tenant2"], auth(users["tenant2"])
    sneaky = f"{me.id}/../{theirs}"
    assert client.get("/api/files/sign", params={"bucket": "tenant-documents", "path": sneaky}, headers=h).status_code == 403
    assert client.get("/api/files/sign", params={"bucket": "tenant-documents", "path": theirs}, headers=h).status_code == 403
    mine = client.post("/api/files/upload?bucket=tenant-documents", files=files, headers=h).json()["path"]
    assert client.get("/api/files/sign", params={"bucket": "tenant-documents", "path": mine}, headers=h).status_code == 200

    from app.core.errors import BadRequest
    from app.core.storage import LocalStorage

    store = LocalStorage(tempfile.mkdtemp())
    for path in ("../receipts/x.pdf", "a/../../x", "/etc/passwd", "a\\..\\x", "a//b", "."):
        with pytest.raises(BadRequest):
            store.read("tenant-documents", path)


def _es256_keys():
    from cryptography.hazmat.primitives.asymmetric import ec

    private = ec.generate_private_key(ec.SECP256R1())
    return private, private.public_key()


def test_supabase_jwt_verification_and_first_login(client, users, monkeypatch):
    import uuid as _uuid
    from datetime import datetime, timedelta, timezone

    import jwt as pyjwt

    from app.core import security
    from app.core.config import settings

    private, public = _es256_keys()
    monkeypatch.setattr(settings, "auth_mode", "supabase")
    monkeypatch.setattr(settings, "supabase_url", "https://abc.supabase.co")
    monkeypatch.setattr(settings, "bootstrap_owner_email", "")

    class FakeJWKS:
        def get_signing_key_from_jwt(self, _token):
            return type("K", (), {"key": public})()

    monkeypatch.setattr(security, "_jwks_client", lambda: FakeJWKS())
    now = datetime.now(timezone.utc)
    new_id = _uuid.uuid4()
    claims = {"sub": str(new_id), "aud": "authenticated", "iss": "https://abc.supabase.co/auth/v1", "email": "newbie@nestdemo.com",
              "exp": int((now + timedelta(hours=1)).timestamp()), "user_metadata": {"full_name": "New Bie", "role": "owner"}}
    token = pyjwt.encode(claims, private, algorithm="ES256", headers={"kid": "k1"})
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert me["id"] == str(new_id) and me["role"] == "tenant" and me["full_name"] == "New Bie"  # user_metadata.role is ignored
    bad_iss = pyjwt.encode({**claims, "iss": "https://evil.example/auth/v1"}, private, algorithm="ES256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad_iss}"}).status_code == 401
    other_private, _ = _es256_keys()
    forged = pyjwt.encode(claims, other_private, algorithm="ES256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    # legacy HS256 projects
    monkeypatch.setattr(settings, "supabase_jwt_secret", "legacy-secret-legacy-secret-legacy-secret")
    hs = pyjwt.encode({**claims, "sub": str(users["tenant"].id)}, "legacy-secret-legacy-secret-legacy-secret", algorithm="HS256")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {hs}"}).json()["email"] == "tenant@nestdemo.com"
    # dev endpoints are gone in Supabase mode
    assert client.post("/api/auth/dev/login", json={"email": "tenant@nestdemo.com"}).status_code == 404


def test_bootstrap_owner_on_first_supabase_login(db, monkeypatch):
    import uuid as _uuid

    from app.core.config import settings
    from app.services.user_service import UserService

    monkeypatch.setattr(settings, "bootstrap_owner_email", "Boss@NestDemo.com")
    user = UserService(db).provision_from_claims({"sub": str(_uuid.uuid4()), "email": "boss@nestdemo.com"})
    assert user.role == "owner"
    second = UserService(db).provision_from_claims({"sub": str(_uuid.uuid4()), "email": "boss2@nestdemo.com"})
    assert second.role == "tenant"


def test_supabase_http_calls_use_the_right_headers(monkeypatch):
    import httpx

    from app.core import realtime, storage
    from app.core.config import settings

    calls = []

    class Resp:
        status_code = 200

        def __init__(self, data=None):
            self._data = data or {}

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    def fake_post(url, **kw):
        calls.append((url, kw.get("headers", {}), kw.get("json")))
        return Resp({"signedURL": "/object/sign/contracts/a/b.pdf?token=t"})

    monkeypatch.setattr(httpx, "post", fake_post)
    new_key = storage.SupabaseStorage("https://abc.supabase.co", "sb_secret_abc")
    assert new_key.signed_url("contracts", "a/b.pdf") == "https://abc.supabase.co/storage/v1/object/sign/contracts/a/b.pdf?token=t"
    assert calls[-1][1] == {"apikey": "sb_secret_abc"}  # new secret keys: apikey header only
    legacy = storage.SupabaseStorage("https://abc.supabase.co", "eyJlegacy")
    legacy.upload("receipts", "u/r.pdf", b"%PDF", "application/pdf")
    assert calls[-1][1]["Authorization"] == "Bearer eyJlegacy" and calls[-1][1]["x-upsert"] == "true"
    monkeypatch.setattr(settings, "supabase_url", "https://abc.supabase.co")
    monkeypatch.setattr(settings, "supabase_secret_key", "sb_secret_abc")
    realtime._send([{"topic": "availability", "event": "changed", "payload": {}, "private": False}])
    assert calls[-1][0] == "https://abc.supabase.co/realtime/v1/api/broadcast" and calls[-1][2]["messages"][0]["topic"] == "availability"
