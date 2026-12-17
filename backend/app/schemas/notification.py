import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class NotificationOut(ORMModel):
    id: uuid.UUID
    type: str
    category: str
    title: str
    message: str
    link: str | None = None
    priority: str
    is_read: bool
    created_at: datetime
    read_at: datetime | None = None


class UnreadCount(BaseModel):
    unread: int
