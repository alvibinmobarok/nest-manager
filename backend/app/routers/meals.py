"""Controller for feature 14 - Mess / Meal Plan Management (Aryan Ahmad Sharar)."""

import uuid
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core import timeutils
from app.core.database import get_db
from app.core.security import ManagerOrOwner, TenantOnly, get_current_user
from app.models.meal import MealSubscription
from app.models.user import User
from app.schemas.meal import (
    CancelIn,
    ExtraMealIn,
    MealCount,
    MealLine,
    MealPlanCreate,
    MealPlanOut,
    MealPlanUpdate,
    SkipIn,
    SkipOut,
    SubscribeIn,
    SubscriptionOut,
)
from app.services.meal_service import MealService, meal_charges

Database = Depends(get_db)
CurrentUser = Depends(get_current_user)

router = APIRouter(prefix="/api/meals", tags=["meals"])


@router.get("/plans", response_model=list[MealPlanOut])
def plans(property_id: uuid.UUID | None = None, user: User = CurrentUser, db: Session = Database):
    return MealService(db).plans_for(user, property_id)


@router.post("/plans", response_model=MealPlanOut, status_code=201)
def create_plan(data: MealPlanCreate, manager: User = ManagerOrOwner, db: Session = Database):
    plan = MealService(db).create_plan(manager, data)
    db.commit()
    return plan


@router.patch("/plans/{plan_id}", response_model=MealPlanOut)
def update_plan(plan_id: uuid.UUID, data: MealPlanUpdate, manager: User = ManagerOrOwner, db: Session = Database):
    plan = MealService(db).update_plan(manager, plan_id, data)
    db.commit()
    return plan


@router.get("/subscription", response_model=SubscriptionOut | None)
def my_subscription(tenant: User = TenantOnly, db: Session = Database):
    svc = MealService(db)
    sub = svc.active_subscription(tenant.id)
    return svc.to_out(sub) if sub else None


@router.post("/subscribe", response_model=SubscriptionOut, status_code=201)
def subscribe(data: SubscribeIn, tenant: User = TenantOnly, db: Session = Database):
    svc = MealService(db)
    sub = svc.subscribe(tenant, data.plan_id, data.start_date)
    db.commit()
    return svc.to_out(sub)


@router.post("/subscriptions/{sub_id}/cancel", response_model=SubscriptionOut)
def cancel(sub_id: uuid.UUID, data: CancelIn, tenant: User = TenantOnly, db: Session = Database):
    svc = MealService(db)
    sub = svc.cancel(tenant, sub_id, data.end_date)
    db.commit()
    return svc.to_out(sub)


@router.get("/skips", response_model=list[SkipOut])
def my_skips(month: date | None = None, tenant: User = TenantOnly, db: Session = Database):
    return MealService(db).skips(tenant, month or timeutils.today())


@router.post("/skips", response_model=SkipOut, status_code=201)
def skip(data: SkipIn, tenant: User = TenantOnly, db: Session = Database):
    svc = MealService(db)
    s = svc.skip(tenant, data.subscription_id, data.meal_date, data.meal_type)
    db.commit()
    return svc.skip_out(s, db.get(MealSubscription, s.subscription_id))


@router.delete("/skips/{skip_id}", status_code=204)
def unskip(skip_id: uuid.UUID, tenant: User = TenantOnly, db: Session = Database):
    MealService(db).unskip(tenant, skip_id)
    db.commit()


@router.get("/subscriptions", response_model=list[SubscriptionOut])
def subscriptions(property_id: uuid.UUID | None = None, manager: User = ManagerOrOwner, db: Session = Database):
    svc = MealService(db)
    return [svc.to_out(s) for s in svc.subscriptions(manager, property_id)]


@router.post("/extras", response_model=MealLine, status_code=201)
def add_extra(data: ExtraMealIn, manager: User = ManagerOrOwner, db: Session = Database):
    extra = MealService(db).add_extra(manager, data)
    db.commit()
    return extra


@router.get("/charges", response_model=list[MealLine])
def charges(month: date | None = None, tenant: User = TenantOnly, db: Session = Database):
    return meal_charges(db, tenant.id, *timeutils.month_bounds(month or timeutils.today()))


@router.get("/counts", response_model=list[MealCount])
def meal_counts(
    property_id: uuid.UUID, day: date | None = None, manager: User = ManagerOrOwner, db: Session = Database
):
    return MealService(db).meal_counts(manager, property_id, day or timeutils.today())
