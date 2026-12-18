"""File storage: Supabase Storage in the team setup, a local folder for offline development.

Browser uploads go straight to Supabase Storage (faculty rule: React uses Supabase
directly for file uploads). The browser then sends only the file *path* to FastAPI, which
checks that the path is inside the user's own folder before saving it.
Files the server creates (contract PDFs, receipts) are uploaded by FastAPI with the
secret key. Private files are always shown through short-lived signed URLs that FastAPI
creates after checking who is asking.
"""

import hashlib
import hmac
import re
import time
import uuid
from pathlib import Path
from urllib.parse import quote, urlencode

import httpx

from app.core.config import settings
from app.core.errors import BadRequest

# bucket -> (public?, can the browser upload into it?)
BUCKETS: dict[str, dict[str, bool]] = {
    "room-photos": {"public": True, "client_upload": True},
    "tenant-documents": {"public": False, "client_upload": True},
    "maintenance-photos": {"public": False, "client_upload": True},
    "contracts": {"public": False, "client_upload": False},
    "receipts": {"public": False, "client_upload": False},
}

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def safe_filename(name: str) -> str:
    name = _SAFE_NAME.sub("-", name or "file").strip("-.") or "file"
    return name[-100:]


def new_user_path(user_id: uuid.UUID, filename: str) -> str:
    """Same convention as the frontend: <user id>/<random uuid>-<file name>."""
    return f"{user_id}/{uuid.uuid4()}-{safe_filename(filename)}"


def validate_user_path(bucket: str, path: str, user_id: uuid.UUID) -> str:
    """Accept only paths inside the uploader's own folder of a client-upload bucket."""
    if bucket not in BUCKETS or not BUCKETS[bucket]["client_upload"]:
        raise BadRequest("Unknown upload bucket.")
    pattern = rf"^{re.escape(str(user_id))}/[0-9a-f-]{{36}}-[A-Za-z0-9._-]{{1,100}}$"
    if not re.match(pattern, path or ""):
        raise BadRequest("Invalid file path. Upload the file again.")
    return path


def check_path(path: str) -> str:
    """Refuse paths that could step outside their folder ("..", absolute paths, backslashes)."""
    parts = (path or "").split("/")
    if not path or path.startswith("/") or "\\" in path or "\x00" in path or any(p in ("", ".", "..") for p in parts):
        raise BadRequest("Invalid file path.")
    return path


def _sign(bucket: str, path: str, expires: int) -> str:
    msg = f"{bucket}/{path}:{expires}".encode()
    return hmac.new(settings.dev_jwt_secret.encode(), msg, hashlib.sha256).hexdigest()


class LocalStorage:
    """Stores files under LOCAL_STORAGE_DIR. Used when STORAGE_BACKEND=local."""

    def __init__(self, base_dir: str):
        self.base = Path(base_dir).resolve()

    def _file(self, bucket: str, path: str) -> Path:
        folder = (self.base / bucket).resolve()
        target = (folder / check_path(path)).resolve()
        if not target.is_relative_to(folder):
            raise BadRequest("Invalid file path.")
        return target

    def upload(self, bucket: str, path: str, data: bytes, content_type: str) -> str:
        target = self._file(bucket, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return path

    def exists(self, bucket: str, path: str) -> bool:
        return self._file(bucket, path).is_file()

    def read(self, bucket: str, path: str) -> bytes:
        return self._file(bucket, path).read_bytes()

    def delete(self, bucket: str, path: str) -> None:
        f = self._file(bucket, path)
        if f.is_file():
            f.unlink()

    def signed_url(self, bucket: str, path: str, expires_in: int = 3600) -> str:
        expires = int(time.time()) + expires_in
        query = urlencode({"bucket": bucket, "path": path, "expires": expires, "sig": _sign(bucket, path, expires)})
        return f"{settings.public_api_url}/api/files/download?{query}"

    def public_url(self, bucket: str, path: str) -> str:
        return f"{settings.public_api_url}/api/files/public/{bucket}/{quote(path)}"

    @staticmethod
    def verify_signature(bucket: str, path: str, expires: int, sig: str) -> bool:
        if expires < int(time.time()):
            return False
        return hmac.compare_digest(_sign(bucket, path, expires), sig or "")


class SupabaseStorage:
    """Talks to the Supabase Storage REST API with the server-only secret key."""

    def __init__(self, url: str, key: str):
        self.base = f"{url}/storage/v1"
        self.headers = {"apikey": key}
        if key.startswith("eyJ"):  # legacy service_role JWT
            self.headers["Authorization"] = f"Bearer {key}"

    def upload(self, bucket: str, path: str, data: bytes, content_type: str) -> str:
        check_path(path)
        r = httpx.post(
            f"{self.base}/object/{bucket}/{quote(path)}",
            content=data,
            headers={**self.headers, "Content-Type": content_type, "x-upsert": "true"},
            timeout=30,
        )
        r.raise_for_status()
        return path

    def exists(self, bucket: str, path: str) -> bool:
        check_path(path)
        r = httpx.head(f"{self.base}/object/authenticated/{bucket}/{quote(path)}", headers=self.headers, timeout=15)
        return r.status_code == 200

    def read(self, bucket: str, path: str) -> bytes:
        check_path(path)
        r = httpx.get(f"{self.base}/object/authenticated/{bucket}/{quote(path)}", headers=self.headers, timeout=30)
        r.raise_for_status()
        return r.content

    def delete(self, bucket: str, path: str) -> None:
        check_path(path)
        httpx.request("DELETE", f"{self.base}/object/{bucket}", json={"prefixes": [path]}, headers=self.headers, timeout=15)

    def signed_url(self, bucket: str, path: str, expires_in: int = 3600) -> str:
        check_path(path)
        r = httpx.post(
            f"{self.base}/object/sign/{bucket}/{quote(path)}",
            json={"expiresIn": expires_in},
            headers=self.headers,
            timeout=15,
        )
        r.raise_for_status()
        signed = r.json().get("signedURL") or r.json().get("signedUrl")
        return f"{self.base}{signed}"

    def public_url(self, bucket: str, path: str) -> str:
        check_path(path)
        return f"{self.base}/object/public/{bucket}/{quote(path)}"


_storage = None


def get_storage():
    global _storage
    if _storage is None:
        if settings.storage_backend == "supabase":
            _storage = SupabaseStorage(settings.supabase_url, settings.supabase_secret_key)
        else:
            _storage = LocalStorage(settings.local_storage_dir)
    return _storage


def file_url(bucket: str, path: str | None, expires_in: int = 3600) -> str | None:
    """Public URL for public buckets, otherwise a short-lived signed URL."""
    if not path:
        return None
    storage = get_storage()
    if BUCKETS.get(bucket, {}).get("public"):
        return storage.public_url(bucket, path)
    try:
        return storage.signed_url(bucket, path, expires_in)
    except httpx.HTTPError:
        return None
