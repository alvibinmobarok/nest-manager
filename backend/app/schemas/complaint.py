import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import Money, NonNegativeMoney, UserBrief

Category = Literal["noise", "cleanliness", "security", "facility", "staff", "neighbour", "food", "other"]


class ComplaintCreate(BaseModel):
    category: Category
    subject: str = Field(min_length=3, max_length=150)
    description: str = Field(min_length=5, max_length=3000)


class ComplaintResponse(BaseModel):
    response: str = Field(min_length=3, max_length=3000)
    resolve: bool = False


class ComplaintRating(BaseModel):
    rating: int = Field(ge=1, le=5)
    feedback: str | None = Field(default=None, max_length=1000)


class ComplaintOut(BaseModel):
    id: uuid.UUID
    tenant: UserBrief
    property_id: uuid.UUID
    property_name: str
    category: str
    subject: str
    description: str
    status: str
    response: str | None = None
    responded_at: datetime | None = None
    escalated: bool
    escalated_at: datetime | None = None
    resolved_at: datetime | None = None
    rating: int | None = None
    feedback: str | None = None
    created_at: datetime
    age_days: int


class ViolationCreate(BaseModel):
    tenant_id: uuid.UUID
    rule: str = Field(min_length=3, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    occurred_on: date
    action: Literal["warning", "fine"] = "warning"
    fine_amount: NonNegativeMoney | None = None


class ViolationOut(BaseModel):
    id: uuid.UUID
    tenant: UserBrief
    property_id: uuid.UUID
    property_name: str
    rule: str
    description: str | None = None
    occurred_on: date
    action: str
    fine_amount: Money
    warning_number: int
    escalated_to_fine: bool = False
    billed: bool
    created_at: datetime


class ViolationPreview(BaseModel):
    previous_warnings: int
    next_action: str
    suggested_fine: Money
