import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMModel, UserBrief


class VisitingRuleIn(BaseModel):
    visiting_start: time = time(9, 0)
    visiting_end: time = time(21, 0)
    max_visitors_per_day: int = Field(default=3, ge=1, le=20)
    overnight_allowed: bool = False
    overnight_requires_approval: bool = True
    max_overnight_per_month: int = Field(default=2, ge=0, le=31)

    @model_validator(mode="after")
    def _hours(self) -> "VisitingRuleIn":
        if self.visiting_end <= self.visiting_start:
            raise ValueError("Visiting hours must end after they start.")
        return self


class VisitingRuleOut(ORMModel, VisitingRuleIn):
    property_id: uuid.UUID


class VisitorCreate(BaseModel):
    visitor_name: str = Field(min_length=2, max_length=120)
    visitor_phone: str | None = Field(default=None, max_length=30)
    relation: str | None = Field(default=None, max_length=60)
    purpose: str | None = Field(default=None, max_length=255)
    visit_date: date
    expected_time: time | None = None
    overnight: bool = False


class Decision(BaseModel):
    approve: bool
    note: str | None = Field(default=None, max_length=500)


class VisitorOut(BaseModel):
    id: uuid.UUID
    tenant: UserBrief
    property_id: uuid.UUID
    visitor_name: str
    visitor_phone: str | None = None
    relation: str | None = None
    purpose: str | None = None
    visit_date: date
    expected_time: time | None = None
    overnight: bool
    status: str
    pass_code: str
    decision_note: str | None = None
    created_at: datetime
    room_label: str | None = None
    entry_at: datetime | None = None
    exit_at: datetime | None = None


class GateLookup(BaseModel):
    code: str = Field(min_length=4, max_length=8)


class VisitorLogOut(BaseModel):
    id: uuid.UUID
    visitor_name: str
    visitor_phone: str | None = None
    tenant: UserBrief
    property_id: uuid.UUID
    entry_at: datetime
    exit_at: datetime | None = None
    late_exit: bool
    note: str | None = None
    recorded_by: str | None = None
