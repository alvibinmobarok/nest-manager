"""MealPlan, MealSubscription and MealSkip (feature 14, class diagram package 04)."""

import uuid
from datetime import date, time
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.errors import Conflict
from app.models.base import Money, Timestamped, UUIDPk, money

MEAL_TYPES = ("breakfast", "lunch", "dinner")
MEAL_TIMES = {"breakfast": time(8, 0), "lunch": time(13, 0), "dinner": time(20, 30)}  # local time


class MealPlan(UUIDPk, Timestamped, Base):
    __tablename__ = "meal_plans"

    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    description: Mapped[str | None] = mapped_column(Text)
    meals_included: Mapped[list] = mapped_column(JSON, default=list)
    monthly_fee: Mapped[Decimal] = mapped_column(Money)
    skip_credit_per_meal: Mapped[Decimal] = mapped_column(Money, default=0)
    skip_cutoff_hours: Mapped[int] = mapped_column(Integer, default=6)
    max_skips_per_month: Mapped[int] = mapped_column(Integer, default=10)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    property = relationship("Property", lazy="joined")

    def calculate_charge(
        self,
        days_subscribed: int,
        days_in_month: int,
        skips: int,
        *,
        fee: Decimal | None = None,
        credit: Decimal | None = None,
    ) -> Decimal:
        """Fee for the days subscribed in a month minus credit for skipped meals (never negative)."""
        fee = self.monthly_fee if fee is None else fee
        credit = self.skip_credit_per_meal if credit is None else credit
        fee = fee * Decimal(days_subscribed) / Decimal(days_in_month)
        return max(Decimal(0), money(fee - credit * skips))


class MealSubscription(UUIDPk, Timestamped, Base):
    __tablename__ = "meal_subscriptions"

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    plan_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meal_plans.id"), index=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)  # exclusive; None = open-ended
    status: Mapped[str] = mapped_column(String(20), default="active")

    # Keep past bills stable when a manager changes the price for new subscribers.
    agreed_fee: Mapped[Decimal] = mapped_column(Money)
    agreed_credit: Mapped[Decimal] = mapped_column(Money)

    plan: Mapped[MealPlan] = relationship(lazy="joined")
    tenant = relationship("User", lazy="joined")

    def subscribe(self) -> None:
        self.status = "active"
        self.agreed_fee = self.plan.monthly_fee
        self.agreed_credit = self.plan.skip_credit_per_meal

    def cancel(self, end_date: date) -> None:
        if self.status != "active":
            raise Conflict("This subscription is not active.")
        self.end_date = max(end_date, self.start_date)
        self.status = "cancelled"

    def covers(self, day: date) -> bool:
        return self.start_date <= day and (self.end_date is None or day < self.end_date)


class MealSkip(UUIDPk, Timestamped, Base):
    __tablename__ = "meal_skips"
    __table_args__ = (UniqueConstraint("subscription_id", "meal_date", "meal_type"),)

    subscription_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meal_subscriptions.id"), index=True)
    meal_date: Mapped[date] = mapped_column(Date)
    meal_type: Mapped[str] = mapped_column(String(20))

    def record_skip(self) -> None:
        if self.meal_type not in MEAL_TYPES:
            raise Conflict("Unknown meal.")


class ExtraMeal(UUIDPk, Timestamped, Base):
    """One additional meal recorded by staff, billed in the month it was served."""

    __tablename__ = "extra_meals"

    subscription_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("meal_subscriptions.id"), index=True)
    meal_date: Mapped[date] = mapped_column(Date, index=True)
    description: Mapped[str] = mapped_column(String(100))
    amount: Mapped[Decimal] = mapped_column(Money)
    recorded_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
