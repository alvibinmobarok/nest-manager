import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.common import Money, UserBrief


class TransferCreate(BaseModel):
    to_bed_id: uuid.UUID
    effective_date: date
    reason: str | None = Field(default=None, max_length=1000)


class TransferOut(BaseModel):
    id: uuid.UUID
    status: str
    tenant: UserBrief
    from_bed: str
    to_bed: str
    to_bed_id: uuid.UUID
    effective_date: date
    reason: str | None = None
    requested_at: datetime
    decided_at: datetime | None = None
    rejection_reason: str | None = None
    old_rent: Money
    new_rent: Money
    rent_difference: Money
    property_name: str


class TransferOption(BaseModel):
    bed_id: uuid.UUID
    label: str
    room_type: str
    monthly_rent: Money
    rent_difference: Money


class MyStay(BaseModel):
    allocation_id: uuid.UUID
    bed_id: uuid.UUID
    bed_label: str
    property_id: uuid.UUID
    property_name: str
    start_date: date
    end_date: date
    monthly_rent: Money
    status: str
