"""TenancyContract and ContractRenewal (feature 7, class diagram package 03).

Contract status: pending_acceptance -> active -> expired | terminated ; pending_acceptance -> cancelled
Renewal status:  pending -> approved | rejected
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core import timeutils
from app.core.database import Base
from app.core.errors import Conflict
from app.models.base import Money, Timestamped, UTCDateTime, UUIDPk


class TenancyContract(UUIDPk, Timestamped, Base):
    __tablename__ = "tenancy_contracts"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    allocation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bed_allocations.id"), index=True)
    bed_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("beds.id"))
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id"), index=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    monthly_rent: Mapped[Decimal] = mapped_column(Money)
    deposit_amount: Mapped[Decimal] = mapped_column(Money)
    notice_period_days: Mapped[int] = mapped_column(Integer, default=30)
    terms: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="pending_acceptance", index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    pdf_path: Mapped[str | None] = mapped_column(String(300))
    accepted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    accepted_name: Mapped[str | None] = mapped_column(String(120))
    decline_reason: Mapped[str | None] = mapped_column(Text)
    terminated_at: Mapped[date | None] = mapped_column(Date)
    termination_reason: Mapped[str | None] = mapped_column(Text)
    reminders_sent: Mapped[list] = mapped_column(JSON, default=list)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    def accept(self, typed_name: str) -> None:
        if self.status != "pending_acceptance":
            raise Conflict("This contract is not waiting for acceptance.")
        if " ".join(typed_name.lower().split()) != " ".join(self.tenant.full_name.lower().split()):
            raise Conflict("Type your full name exactly as shown on the contract to sign it.")
        self.status = "active"
        self.accepted_at = timeutils.utcnow()
        self.accepted_name = typed_name.strip()

    def is_expiring(self, within_days: int = 30, today: date | None = None) -> bool:
        today = today or timeutils.today()
        return self.status == "active" and 0 <= (self.end_date - today).days <= within_days

    def terminate(self, on: date, reason: str) -> None:
        if self.status not in ("active", "expired"):
            raise Conflict("Only an active contract can be terminated.")
        self.status = "terminated"
        self.terminated_at, self.termination_reason = on, reason

    @property
    def days_left(self) -> int:
        return (self.end_date - timeutils.today()).days

    # Declared last: the name "property" would hide Python's @property decorator above.
    tenant = relationship("User", foreign_keys=[tenant_id], lazy="joined")
    bed = relationship("Bed", lazy="joined")
    property = relationship("Property", lazy="joined")
    renewals: Mapped[list["ContractRenewal"]] = relationship(back_populates="contract", order_by="ContractRenewal.created_at.desc()")


class ContractRenewal(UUIDPk, Timestamped, Base):
    __tablename__ = "contract_renewals"

    contract_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tenancy_contracts.id"), index=True)
    requested_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    proposed_end_date: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    new_monthly_rent: Mapped[Decimal | None] = mapped_column(Money)
    decision_reason: Mapped[str | None] = mapped_column(Text)
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    contract: Mapped[TenancyContract] = relationship(back_populates="renewals")

    def request(self) -> None:
        self.status = "pending"

    def approve(self, manager_id: uuid.UUID, new_rent: Decimal | None) -> None:
        if self.status != "pending":
            raise Conflict("This renewal was already decided.")
        self.status, self.new_monthly_rent = "approved", new_rent
        self.decided_by_id, self.decided_at = manager_id, timeutils.utcnow()

    def reject(self, manager_id: uuid.UUID, reason: str) -> None:
        if self.status != "pending":
            raise Conflict("This renewal was already decided.")
        self.status, self.decision_reason = "rejected", reason
        self.decided_by_id, self.decided_at = manager_id, timeutils.utcnow()
