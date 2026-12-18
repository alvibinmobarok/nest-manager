"""Controller: local file storage for offline development.

With Supabase (STORAGE_BACKEND=supabase) the browser uploads straight to Supabase
Storage and these upload/download routes are not used.
"""

import mimetypes

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import Response

from app.core.config import settings
from app.core.errors import BadRequest
from app.core.security import get_current_user
from app.core.storage import ALLOWED_CONTENT_TYPES, BUCKETS, LocalStorage, file_url, get_storage, new_user_path, validate_user_path
from app.models.user import User

router = APIRouter(prefix="/api/files", tags=["files"])


@router.post("/upload")
async def upload(bucket: str = Query(...), file: UploadFile = File(...), user: User = Depends(get_current_user)):
    if settings.storage_backend != "local":
        raise HTTPException(400, "Uploads go directly to Supabase Storage in this setup.")
    if bucket not in BUCKETS or not BUCKETS[bucket]["client_upload"]:
        raise HTTPException(400, "Unknown upload bucket.")
    content_type = file.content_type or mimetypes.guess_type(file.filename or "")[0] or ""
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(400, "Only JPG, PNG, WEBP images and PDF files are allowed.")
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(400, f"File is larger than {settings.max_upload_mb} MB.")
    path = new_user_path(user.id, file.filename or "file")
    get_storage().upload(bucket, path, data, content_type)
    return {"bucket": bucket, "path": path, "file_name": file.filename, "content_type": content_type, "url": file_url(bucket, path)}


@router.get("/download")
def download(bucket: str, path: str, expires: int, sig: str):
    if settings.storage_backend != "local" or not LocalStorage.verify_signature(bucket, path, expires, sig):
        raise HTTPException(403, "This link is invalid or has expired.")
    storage = get_storage()
    if not storage.exists(bucket, path):
        raise HTTPException(404, "File not found.")
    media = mimetypes.guess_type(path)[0] or "application/octet-stream"
    return Response(storage.read(bucket, path), media_type=media)


@router.get("/public/{bucket}/{path:path}")
def public_file(bucket: str, path: str):
    if settings.storage_backend != "local" or not BUCKETS.get(bucket, {}).get("public"):
        raise HTTPException(404, "Not found.")
    storage = get_storage()
    if not storage.exists(bucket, path):
        raise HTTPException(404, "File not found.")
    return Response(storage.read(bucket, path), media_type=mimetypes.guess_type(path)[0] or "application/octet-stream")


@router.get("/sign")
def sign_own_file(bucket: str, path: str, user: User = Depends(get_current_user)):
    """A viewing link for a file in the caller's own folder (e.g. preview after upload)."""
    try:
        validate_user_path(bucket, path, user.id)  # exactly <your id>/<uuid>-<name>, nothing else
    except BadRequest:
        raise HTTPException(403, "You can only open your own uploads here.") from None
    return {"url": file_url(bucket, path)}
