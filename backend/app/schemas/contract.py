import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import Money, NonNegativeMoney, ORMModel, PositiveMoney, UserBrief


class ContractCreate(BaseModel):
    allocation_id: uuid.UUID
    monthly_rent: PositiveMoney | None = None
    deposit_amount: NonNegativeMoney | None = None
    notice_period_days: int = Field(default=30, ge=0, le=180)
    extra_terms: str | None = Field(default=None, max_length=3000)


class ContractAccept(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)


class RenewalCreate(BaseModel):
    proposed_end_date: date
    note: str | None = Field(default=None, max_length=1000)


class RenewalDecision(BaseModel):
    approve: bool
    reason: str | None = Field(default=None, max_length=1000)
    new_monthly_rent: PositiveMoney | None = None


class RenewalOut(ORMModel):
    id: uuid.UUID
    proposed_end_date: date
    note: str | None = None
    status: str
    new_monthly_rent: Money | None = None
    decision_reason: str | None = None
    created_at: datetime
    decided_at: datetime | None = None


class ContractOut(BaseModel):
    id: uuid.UUID
    status: str
    display_status: str
    tenant: UserBrief
    property_id: uuid.UUID
    property_name: str
    bed_label: str
    allocation_id: uuid.UUID
    start_date: date
    end_date: date
    days_left: int
    monthly_rent: Money
    deposit_amount: Money
    notice_period_days: int
    terms: str
    version: int
    accepted_at: datetime | None = None
    accepted_name: str | None = None
    decline_reason: str | None = None
    terminated_at: date | None = None
    termination_reason: str | None = None
    created_at: datetime
    renewals: list[RenewalOut] = []
    pdf_url: str | None = None


class PendingAllocation(BaseModel):
    allocation_id: uuid.UUID
    tenant: UserBrief
    bed_label: str
    property_name: str
    start_date: date
    end_date: date
    monthly_rent: Money
    suggested_deposit: Money
