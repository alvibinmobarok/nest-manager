import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import Money, NonNegativeMoney

Category = Literal["furniture", "appliance", "electronics", "fixture", "other"]
Condition = Literal["good", "fair", "damaged", "missing"]


class AssetCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    category: Category = "furniture"
    quantity: int = Field(default=1, ge=0, le=500)
    condition: Condition = "good"
    unit_cost: NonNegativeMoney = 0
    notes: str | None = Field(default=None, max_length=500)


class AssetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    category: Category | None = None
    condition: Condition | None = None
    unit_cost: NonNegativeMoney | None = None
    notes: str | None = Field(default=None, max_length=500)


class QuantityAdjust(BaseModel):
    delta: int = Field(ge=-500, le=500)


class AssetOut(BaseModel):
    id: uuid.UUID
    room_id: uuid.UUID
    room_label: str
    property_id: uuid.UUID
    name: str
    category: str
    quantity: int
    condition: str
    unit_cost: Money
    replacement_value: Money
    notes: str | None = None
    updated_at: datetime


class AssetSummary(BaseModel):
    total_items: int
    by_condition: dict[str, int]
    attention: list[AssetOut]
    estimated_loss: Money
