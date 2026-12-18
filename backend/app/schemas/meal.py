import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Money, NonNegativeMoney, ORMModel, PositiveMoney

MealType = Literal["breakfast", "lunch", "dinner"]


class MealPlanCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    property_id: uuid.UUID
    name: str = Field(min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    meals_included: list[MealType] = Field(min_length=1)
    monthly_fee: PositiveMoney
    skip_credit_per_meal: NonNegativeMoney = 0
    skip_cutoff_hours: int = Field(default=6, ge=0, le=72)
    max_skips_per_month: int = Field(default=10, ge=0, le=93)


class MealPlanUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=2, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    meals_included: list[MealType] | None = Field(default=None, min_length=1)
    monthly_fee: PositiveMoney | None = None
    skip_credit_per_meal: NonNegativeMoney | None = None
    skip_cutoff_hours: int | None = Field(default=None, ge=0, le=72)
    max_skips_per_month: int | None = Field(default=None, ge=0, le=93)
    is_active: bool | None = None


class MealPlanOut(ORMModel):
    id: uuid.UUID
    property_id: uuid.UUID
    name: str
    description: str | None = None
    meals_included: list[str]
    monthly_fee: Money
    skip_credit_per_meal: Money
    skip_cutoff_hours: int
    max_skips_per_month: int
    is_active: bool


class SubscribeIn(BaseModel):
    plan_id: uuid.UUID
    start_date: date


class CancelIn(BaseModel):
    end_date: date | None = None


class SubscriptionOut(BaseModel):
    id: uuid.UUID
    plan: MealPlanOut
    tenant_name: str
    start_date: date
    end_date: date | None = None
    status: str
    skips_this_month: int = 0


class SkipIn(BaseModel):
    subscription_id: uuid.UUID
    meal_date: date
    meal_type: MealType


class SkipOut(ORMModel):
    id: uuid.UUID
    subscription_id: uuid.UUID
    meal_date: date
    meal_type: str
    created_at: datetime
    can_undo: bool


class ExtraMealIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    subscription_id: uuid.UUID
    meal_date: date
    description: str = Field(min_length=2, max_length=100)
    amount: PositiveMoney


class MealLine(BaseModel):
    description: str
    amount: Money


class MealCount(BaseModel):
    meal_type: str
    subscribed: int
    skipped: int
    to_prepare: int
