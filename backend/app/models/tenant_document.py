"""TenantDocument (feature 9, class diagram package 01). Status: pending -> verified | rejected."""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import timeutils
from app.core.database import Base
from app.core.errors import Conflict
from app.models.base import Timestamped, UTCDateTime, UUIDPk

DOCUMENT_TYPES = ("nid", "student_id", "passport", "birth_certificate", "photo", "income_proof", "other")


class TenantDocument(UUIDPk, Timestamped, Base):
    __tablename__ = "tenant_documents"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    document_type: Mapped[str] = mapped_column(String(30))
    file_name: Mapped[str] = mapped_column(String(150))
    content_type: Mapped[str | None] = mapped_column(String(60))
    storage_path: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    verified_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    tenant = relationship("User", foreign_keys=[tenant_id], lazy="joined")
    verified_by = relationship("User", foreign_keys=[verified_by_id])

    def request_verification(self) -> None:
        self.status = "pending"
        self.rejection_reason = None

    def mark_verified(self, manager_id: uuid.UUID) -> None:
        if self.status == "verified":
            raise Conflict("Already verified.")
        self.status = "verified"
        self.verified_by_id, self.verified_at, self.rejection_reason = manager_id, timeutils.utcnow(), None

    def mark_rejected(self, manager_id: uuid.UUID, reason: str) -> None:
        self.status = "rejected"
        self.verified_by_id, self.verified_at, self.rejection_reason = manager_id, timeutils.utcnow(), reason
