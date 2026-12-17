"""Notification (feature 18, class diagram package 05)."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core import timeutils
from app.core.database import Base
from app.models.base import UTCDateTime, UUIDPk


class Notification(UUIDPk, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("user_id", "dedupe_key"),
        Index("ix_notifications_user_unread", "user_id", "is_read"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String(60))  # the event name, e.g. "booking.approved"
    category: Mapped[str] = mapped_column(String(30), default="general")
    title: Mapped[str] = mapped_column(String(150))
    message: Mapped[str] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(255))
    priority: Mapped[str] = mapped_column(String(10), default="normal")
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    dedupe_key: Mapped[str | None] = mapped_column(String(150))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=timeutils.utcnow, index=True)

    def dispatch(self) -> None:
        self.created_at = timeutils.utcnow()
        self.is_read = False

    def mark_read(self) -> None:
        if not self.is_read:
            self.is_read, self.read_at = True, timeutils.utcnow()
