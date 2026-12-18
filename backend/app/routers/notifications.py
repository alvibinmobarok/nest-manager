"""Controller for feature 18 - Real-Time Notification System (Md Ashfaqul Awal)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.notification import NotificationOut, UnreadCount
from app.services.notification_service import NotificationService

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(unread_only: bool = False, limit: int = 30, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return NotificationService(db).list_for(user, unread_only, limit)


@router.get("/unread-count", response_model=UnreadCount)
def unread_count(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"unread": NotificationService(db).unread_count(user)}


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    note = NotificationService(db).mark_read(user, notification_id)
    db.commit()
    return note


@router.post("/read-all")
def mark_all_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    count = NotificationService(db).mark_all_read(user)
    db.commit()
    return {"marked": count}


@router.delete("/{notification_id}", status_code=204)
def delete_notification(notification_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    NotificationService(db).delete(user, notification_id)
    db.commit()
