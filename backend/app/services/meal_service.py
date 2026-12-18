"""Feature 14 - Mess / Meal Plan Management (Aryan Ahmad Sharar).

Tenants subscribe to a property's meal plan and can skip individual meals before the
plan's cut-off time (e.g. 6 hours before lunch), up to a monthly limit; every skip earns a
credit. The monthly meal charge (fee for the days subscribed minus skip credits) is added
to the tenant's invoice automatically through the billing charge registry. The kitchen
sees how many meals to cook per meal and day.
"""

import uuid
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import timeutils
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.core.permissions import ensure_can_manage, managed_property_ids
from app.core.registry import Charge, register_charge_provider
from app.models.meal import (
    MEAL_TIMES,
    MEAL_TYPES,
    ExtraMeal,
    MealPlan,
    MealSkip,
    MealSubscription,
)
from app.models.property import Property
from app.models.user import User
from app.schemas.meal import (
    ExtraMealIn,
    MealPlanCreate,
    MealPlanOut,
    MealPlanUpdate,
    SkipOut,
)
from app.services.allocation_service import AllocationService


class MealService:
    def __init__(self, db: Session):
        self.db = db

    # ---- plans -----------------------------------------------------------------------
    def plans_for(self, user: User, property_id: uuid.UUID | None = None) -> list[MealPlan]:
        if user.role not in ("tenant", "manager", "owner"):
            raise Forbidden("Meal plans are for tenants and property managers.")
        stmt = select(MealPlan).order_by(MealPlan.monthly_fee)
        if user.role == "tenant":
            stmt = stmt.where(MealPlan.is_active.is_(True))
            stay = AllocationService(self.db).current_for_tenant(user.id, include_upcoming=False)
            if stay is None:
                return []
            stmt = stmt.where(MealPlan.property_id == stay.bed.room.property_id)
        else:
            ids = managed_property_ids(self.db, user)
            if ids is not None:
                stmt = stmt.where(MealPlan.property_id.in_(ids))
        if property_id:
            stmt = stmt.where(MealPlan.property_id == property_id)
        return list(self.db.scalars(stmt))

    def create_plan(self, manager: User, data: MealPlanCreate) -> MealPlan:
        ensure_can_manage(self.db, manager, data.property_id)
        if self.db.get(Property, data.property_id) is None:
            raise NotFound("Property not found.")
        values = data.model_dump()
        values["meals_included"] = [m for m in MEAL_TYPES if m in values["meals_included"]]
        plan = MealPlan(**values)
        self.db.add(plan)
        self.db.flush()
        return plan

    def update_plan(self, manager: User, plan_id: uuid.UUID, data: MealPlanUpdate) -> MealPlan:
        plan = self.db.get(MealPlan, plan_id)
        if plan is None:
            raise NotFound("Meal plan not found.")
        ensure_can_manage(self.db, manager, plan.property_id)
        for key, value in data.model_dump(exclude_unset=True).items():
            if value is not None or key == "description":
                setattr(plan, key, [m for m in MEAL_TYPES if m in value] if key == "meals_included" else value)
        self.db.flush()
        return plan

    # ---- subscriptions ---------------------------------------------------------------
    def active_subscription(self, tenant_id: uuid.UUID, on: date | None = None) -> MealSubscription | None:
        on = on or timeutils.today()
        subs = self.db.scalars(
            select(MealSubscription)
            .where(MealSubscription.tenant_id == tenant_id)
            .order_by(MealSubscription.start_date.desc())
        )
        for sub in subs:
            if (sub.end_date is None or sub.end_date > on) and sub.end_date != sub.start_date:
                return sub
        return None

    def subscribe(self, tenant: User, plan_id: uuid.UUID, start: date) -> MealSubscription:
        if tenant.role != "tenant":
            raise Forbidden("Only tenants subscribe to meal plans.")
        plan = self.db.get(MealPlan, plan_id)
        if plan is None or not plan.is_active:
            raise NotFound("Meal plan not found.")
        if start < timeutils.today():
            raise BadRequest("The start date cannot be in the past.")
        # Serialize concurrent subscriptions for the same tenant on PostgreSQL.
        self.db.scalar(select(User.id).where(User.id == tenant.id).with_for_update())
        stay = AllocationService(self.db).current_for_tenant(tenant.id, on=start, include_upcoming=False)
        if stay is None or stay.bed.room.property_id != plan.property_id:
            raise BadRequest("You can only subscribe to meal plans of the property where you stay.")
        if self.active_subscription(tenant.id, start) is not None:
            raise Conflict("You already have a meal subscription. Cancel it before choosing another plan.")
        sub = MealSubscription(tenant_id=tenant.id, plan=plan, start_date=start, end_date=stay.end_date)
        sub.subscribe()
        self.db.add(sub)
        self.db.flush()
        return sub

    def cancel(self, tenant: User, sub_id: uuid.UUID, end: date | None) -> MealSubscription:
        sub = self._own(tenant, sub_id)
        end = end or timeutils.today()
        if sub.end_date and end > sub.end_date:
            raise BadRequest("The end date cannot extend your subscription.")
        if end < timeutils.today():
            raise BadRequest("The end date cannot be in the past.")
        sub.cancel(end)
        # skips after the end no longer matter
        for skip in self.db.scalars(
            select(MealSkip).where(MealSkip.subscription_id == sub.id, MealSkip.meal_date >= sub.end_date)
        ):
            self.db.delete(skip)
        self.db.flush()
        return sub

    # ---- skips -----------------------------------------------------------------------
    def skip(self, tenant: User, sub_id: uuid.UUID, day: date, meal_type: str) -> MealSkip:
        sub = self._own(tenant, sub_id)
        if meal_type not in (sub.plan.meals_included or []):
            raise BadRequest(f"{meal_type.title()} is not part of your plan.")
        if not sub.covers(day):
            raise BadRequest("Your subscription does not cover that day.")
        cutoff = timeutils.local_datetime(day, MEAL_TIMES[meal_type]) - timedelta(hours=sub.plan.skip_cutoff_hours)
        if timeutils.local_now() >= cutoff:
            raise BadRequest(f"Too late: {meal_type} skips close {sub.plan.skip_cutoff_hours} hours before the meal.")
        first, nxt = timeutils.month_bounds(day)
        used = self.db.scalar(
            select(func.count(MealSkip.id)).where(
                MealSkip.subscription_id == sub.id, MealSkip.meal_date >= first, MealSkip.meal_date < nxt
            )
        )
        if used >= sub.plan.max_skips_per_month:
            raise Conflict(f"You have used all {sub.plan.max_skips_per_month} skips for this month.")
        exists = self.db.scalar(
            select(MealSkip.id).where(
                MealSkip.subscription_id == sub.id, MealSkip.meal_date == day, MealSkip.meal_type == meal_type
            )
        )
        if exists:
            raise Conflict("Already skipped.")
        skip = MealSkip(subscription_id=sub.id, meal_date=day, meal_type=meal_type)
        skip.record_skip()
        self.db.add(skip)
        self.db.flush()
        return skip

    @staticmethod
    def skip_out(skip: MealSkip, sub: MealSubscription) -> SkipOut:
        cutoff = timeutils.local_datetime(skip.meal_date, MEAL_TIMES[skip.meal_type]) - timedelta(
            hours=sub.plan.skip_cutoff_hours
        )
        return SkipOut(
            id=skip.id,
            subscription_id=skip.subscription_id,
            meal_date=skip.meal_date,
            meal_type=skip.meal_type,
            created_at=skip.created_at,
            can_undo=timeutils.local_now() < cutoff,
        )

    def unskip(self, tenant: User, skip_id: uuid.UUID) -> None:
        skip = self.db.get(MealSkip, skip_id)
        if skip is None:
            raise NotFound("Skip not found.")
        sub = self._own(tenant, skip.subscription_id)
        if not self.skip_out(skip, sub).can_undo:
            raise BadRequest("Too late to undo this skip.")
        self.db.delete(skip)
        self.db.flush()

    def skips(self, tenant: User, month: date) -> list[SkipOut]:
        first, nxt = timeutils.month_bounds(month)
        rows = self.db.execute(
            select(MealSkip, MealSubscription)
            .join(MealSubscription)
            .where(MealSubscription.tenant_id == tenant.id, MealSkip.meal_date >= first, MealSkip.meal_date < nxt)
            .order_by(MealSkip.meal_date, MealSkip.meal_type)
        )
        return [self.skip_out(skip, sub) for skip, sub in rows]

    def add_extra(self, manager: User, data: ExtraMealIn) -> ExtraMeal:
        sub = self.db.get(MealSubscription, data.subscription_id)
        if sub is None:
            raise NotFound("Subscription not found.")
        ensure_can_manage(self.db, manager, sub.plan.property_id)
        if data.meal_date > timeutils.today() or not sub.covers(data.meal_date):
            raise BadRequest("Choose a day already covered by the subscription.")
        extra = ExtraMeal(**data.model_dump(), recorded_by_id=manager.id)
        self.db.add(extra)
        self.db.flush()
        return extra

    # ---- manager views -----------------------------------------------------------------
    def subscriptions(self, manager: User, property_id: uuid.UUID | None = None) -> list[MealSubscription]:
        stmt = select(MealSubscription).join(MealPlan).order_by(MealSubscription.start_date.desc())
        ids = managed_property_ids(self.db, manager)
        if ids is not None:
            stmt = stmt.where(MealPlan.property_id.in_(ids))
        if property_id:
            stmt = stmt.where(MealPlan.property_id == property_id)
        return list(self.db.scalars(stmt))

    def meal_counts(self, manager: User, property_id: uuid.UUID, day: date) -> list[dict]:
        ensure_can_manage(self.db, manager, property_id)
        subs = [s for s in self.subscriptions(manager, property_id) if s.covers(day)]
        if not subs:
            return []
        skipped = set(
            self.db.execute(
                select(MealSkip.subscription_id, MealSkip.meal_type).where(
                    MealSkip.meal_date == day,
                    MealSkip.subscription_id.in_([sub.id for sub in subs]),
                )
            ).all()
        )
        out = []
        for meal in MEAL_TYPES:
            eligible = [s for s in subs if meal in (s.plan.meals_included or [])]
            n_skip = sum(1 for s in eligible if (s.id, meal) in skipped)
            out.append(
                {
                    "meal_type": meal,
                    "subscribed": len(eligible),
                    "skipped": n_skip,
                    "to_prepare": len(eligible) - n_skip,
                }
            )
        return out

    # ---- helpers -----------------------------------------------------------------
    def _own(self, tenant: User, sub_id: uuid.UUID) -> MealSubscription:
        sub = self.db.scalar(
            select(MealSubscription).where(MealSubscription.id == sub_id).with_for_update(of=MealSubscription)
        )
        if sub is None or sub.tenant_id != tenant.id:
            raise NotFound("Subscription not found.")
        return sub

    def to_out(self, sub: MealSubscription) -> dict:
        first, nxt = timeutils.month_bounds(timeutils.today())
        used = self.db.scalar(
            select(func.count(MealSkip.id)).where(
                MealSkip.subscription_id == sub.id, MealSkip.meal_date >= first, MealSkip.meal_date < nxt
            )
        )
        plan = MealPlanOut.model_validate(sub.plan).model_copy(
            update={
                "monthly_fee": sub.agreed_fee,
                "skip_credit_per_meal": sub.agreed_credit,
            }
        )
        status = "scheduled" if sub.start_date > timeutils.today() and sub.status == "active" else sub.status
        if sub.end_date and sub.end_date <= timeutils.today() and status == "active":
            status = "ended"
        return {
            "id": sub.id,
            "plan": plan,
            "tenant_name": sub.tenant.full_name,
            "start_date": sub.start_date,
            "end_date": sub.end_date,
            "status": status,
            "skips_this_month": used or 0,
        }


@register_charge_provider("meals")
def meal_charges(db: Session, tenant_id: uuid.UUID, period_start: date, period_end: date) -> list[Charge]:
    """Billing hook: one invoice line per meal subscription active in the month."""
    charges = []
    dim = timeutils.days_in_month(period_start)
    subs = db.scalars(select(MealSubscription).where(MealSubscription.tenant_id == tenant_id))
    for sub in subs:
        end = sub.end_date or period_end
        days = timeutils.overlap_days(sub.start_date, end, period_start, period_end)
        if days <= 0:
            continue
        skips = (
            db.scalar(
                select(func.count(MealSkip.id)).where(
                    MealSkip.subscription_id == sub.id,
                    MealSkip.meal_date >= period_start,
                    MealSkip.meal_date < period_end,
                )
            )
            or 0
        )
        amount = sub.plan.calculate_charge(days, dim, skips, fee=sub.agreed_fee, credit=sub.agreed_credit)
        duration = f"{days} day" if days == 1 else f"{days} days"
        if skips:
            duration += ", 1 meal skipped" if skips == 1 else f", {skips} meals skipped"
        label = f"Meal plan: {sub.plan.name} ({duration})"
        charges.append(
            Charge(
                category="meal",
                description=label,
                amount=amount,
                source_type="meal_subscription",
                source_id=str(sub.id),
            )
        )
    extras = db.scalars(
        select(ExtraMeal)
        .join(MealSubscription)
        .where(
            MealSubscription.tenant_id == tenant_id,
            ExtraMeal.meal_date >= period_start,
            ExtraMeal.meal_date < period_end,
        )
        .order_by(ExtraMeal.meal_date)
    )
    for extra in extras:
        charges.append(
            Charge(
                category="meal",
                description=f"{extra.description} ({extra.meal_date:%d %b})",
                amount=extra.amount,
                source_type="extra_meal",
                source_id=str(extra.id),
            )
        )
    return charges
