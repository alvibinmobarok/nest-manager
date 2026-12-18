"""Controller: staff accounts and user directory (owner / manager)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import get_or_404
from app.core.security import ManagerOrOwner
from app.models.user import User
from app.schemas.user import StaffCreate, UserAdminUpdate, UserOut
from app.services.user_service import UserService

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("", response_model=list[UserOut])
def list_users(role: str | None = None, q: str | None = None, actor: User = ManagerOrOwner, db: Session = Depends(get_db)):
    return UserService(db).list_users(actor, role=role, q=q)


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: uuid.UUID, _actor: User = ManagerOrOwner, db: Session = Depends(get_db)):
    return get_or_404(db, User, user_id, "User")


@router.post("/staff", response_model=UserOut, status_code=201)
def create_staff(data: StaffCreate, actor: User = ManagerOrOwner, db: Session = Depends(get_db)):
    user = UserService(db).create_staff(actor, data)
    db.commit()
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: uuid.UUID, data: UserAdminUpdate, actor: User = ManagerOrOwner, db: Session = Depends(get_db)):
    user = UserService(db).update_user(actor, user_id, data)
    db.commit()
    return user
