"""Controller: sign-in support and the current user's own account."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.realtime import realtime_enabled
from app.core.security import create_dev_token, get_current_user
from app.models.user import User
from app.schemas.user import AppConfig, ContactUpdate, DevLogin, DevRegister, TokenOut, UserOut
from app.services.user_service import UserService

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _dev_only() -> None:
    if settings.auth_mode != "dev":
        raise HTTPException(status_code=404, detail="Dev login is disabled. Sign in with Supabase.")


@router.get("/config", response_model=AppConfig)
def app_config():
    """Public: tells the frontend how this backend is configured."""
    return AppConfig(
        auth_mode=settings.auth_mode,
        storage_backend=settings.storage_backend,
        payment_gateway=settings.payment_gateway,
        signaling=settings.signaling_mode,
        realtime=realtime_enabled(),
        currency=settings.currency,
        timezone=settings.app_timezone,
        environment=settings.environment,
    )


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(data: ContactUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.update_contact(phone=data.phone, full_name=data.full_name)
    db.commit()
    return user


@router.get("/dev/users", response_model=list[UserOut], dependencies=[Depends(_dev_only)])
def dev_users(db: Session = Depends(get_db)):
    """Dev mode only: demo accounts shown on the login page."""
    return list(db.scalars(select(User).where(User.is_active.is_(True)).order_by(User.role, User.full_name)))


@router.post("/dev/login", response_model=TokenOut, dependencies=[Depends(_dev_only)])
def dev_login(data: DevLogin, db: Session = Depends(get_db)):
    user = UserService(db).by_email(data.email)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="No active demo account with this email.")
    return TokenOut(access_token=create_dev_token(user.id), user=UserOut.model_validate(user))


@router.post("/dev/register", response_model=TokenOut, dependencies=[Depends(_dev_only)])
def dev_register(data: DevRegister, db: Session = Depends(get_db)):
    user = UserService(db).dev_register(data.email, data.full_name, data.phone)
    db.commit()
    return TokenOut(access_token=create_dev_token(user.id), user=UserOut.model_validate(user))
