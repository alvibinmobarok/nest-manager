"""Authentication and role checks.

Supabase mode (team setup): the browser signs in with Supabase Auth and sends the access
token to FastAPI as "Authorization: Bearer <token>". FastAPI verifies the token's
signature (JWKS public keys for new projects, or the legacy HS256 secret), then loads the
user's role from our own `users` table. Roles are never read from user_metadata, because
users can edit that themselves.

Dev mode (offline): FastAPI signs short-lived tokens for seeded demo users.
"""

import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.user import User

bearer = HTTPBearer(auto_error=False)
DEV_ISSUER = "nestmanager-dev"


def create_dev_token(user_id: uuid.UUID, hours: int = 12) -> str:
    if settings.auth_mode != "dev":
        raise RuntimeError("Dev tokens are only available when AUTH_MODE=dev")
    now = datetime.now(timezone.utc)  # real clock: JWT expiry is always checked against real time
    claims = {
        "sub": str(user_id),
        "aud": "authenticated",
        "iss": DEV_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=hours)).timestamp()),
    }
    return jwt.encode(claims, settings.dev_jwt_secret, algorithm="HS256")


@lru_cache
def _jwks_client() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{settings.supabase_url}/auth/v1/.well-known/jwks.json", cache_keys=True, lifespan=3600)


def decode_token(token: str) -> dict:
    """Verify a bearer token and return its claims. Raises jwt.PyJWTError if invalid."""
    if settings.auth_mode == "dev":
        return jwt.decode(
            token, settings.dev_jwt_secret, algorithms=["HS256"], audience="authenticated", issuer=DEV_ISSUER
        )
    header = jwt.get_unverified_header(token)
    alg = header.get("alg")
    issuer = f"{settings.supabase_url}/auth/v1"
    if alg == "HS256":
        if not settings.supabase_jwt_secret:
            raise jwt.InvalidTokenError("This project signs tokens with HS256; set SUPABASE_JWT_SECRET.")
        return jwt.decode(token, settings.supabase_jwt_secret, algorithms=["HS256"], audience="authenticated", issuer=issuer)
    if alg not in ("ES256", "RS256", "EdDSA"):
        raise jwt.InvalidTokenError(f"Unsupported token algorithm {alg}")
    key = _jwks_client().get_signing_key_from_jwt(token)
    return jwt.decode(token, key.key, algorithms=[alg], audience="authenticated", issuer=issuer)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise _unauthorized("Not signed in.")
    try:
        claims = decode_token(credentials.credentials)
        user_id = uuid.UUID(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise _unauthorized("Invalid or expired session. Please sign in again.") from exc

    user = db.get(User, user_id)
    if user is None and settings.auth_mode == "supabase":
        # First request after a Supabase sign-up: create the profile (role: tenant,
        # or owner for BOOTSTRAP_OWNER_EMAIL).
        from app.services.user_service import UserService

        user = UserService(db).provision_from_claims(claims)
        db.commit()
    if user is None:
        raise _unauthorized("Account not found.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is deactivated.")
    return user


def require_roles(*roles: str):
    """Dependency factory: allow only the given roles."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have permission for this action.")
        return user

    return checker


# Handy shortcuts used by many routers
CurrentUser = Depends(get_current_user)
ManagerOrOwner = Depends(require_roles("owner", "manager"))
OwnerOnly = Depends(require_roles("owner"))
TenantOnly = Depends(require_roles("tenant"))
