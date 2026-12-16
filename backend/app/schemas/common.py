"""Building blocks shared by all schema modules."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

# Money is stored as Decimal (exact) but sent to the browser as a JSON number.
Money = Annotated[Decimal, PlainSerializer(lambda v: float(v), return_type=float, when_used="json")]
PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2), PlainSerializer(lambda v: float(v), return_type=float, when_used="json")]
NonNegativeMoney = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2), PlainSerializer(lambda v: float(v), return_type=float, when_used="json")]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserBrief(ORMModel):
    id: uuid.UUID
    full_name: str
    email: str
    role: str
    phone: str | None = None


class Message(BaseModel):
    detail: str


class Reason(BaseModel):
    """A short explanation, e.g. why a request was rejected."""

    reason: str = Field(min_length=3, max_length=1000)


class UploadRef(BaseModel):
    """A file the browser already uploaded to storage."""

    bucket: str
    path: str
    file_name: str | None = None
    content_type: str | None = None


class TimestampedOut(ORMModel):
    created_at: datetime
