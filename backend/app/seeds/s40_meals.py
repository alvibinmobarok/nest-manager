"""Demo meal plans, subscriptions and skips (feature 14 - Aryan Ahmad Sharar)."""

from datetime import timedelta
from decimal import Decimal

from app.models.meal import MealPlan, MealSkip, MealSubscription

ORDER = 40


def run(db, ctx) -> None:
    green = ctx["properties"]["green"]
    standard = MealPlan(
        property_id=green.id,
        name="Standard (breakfast + dinner)",
        meals_included=["breakfast", "dinner"],
        monthly_fee=Decimal(3000),
        skip_credit_per_meal=Decimal(40),
        skip_cutoff_hours=6,
        max_skips_per_month=10,
        description="Home-style breakfast and dinner in the dining hall.",
    )
    full = MealPlan(
        property_id=green.id,
        name="Full board",
        meals_included=["breakfast", "lunch", "dinner"],
        monthly_fee=Decimal(4500),
        skip_credit_per_meal=Decimal(50),
        skip_cutoff_hours=6,
        max_skips_per_month=12,
        description="Three meals a day.",
    )
    db.add_all([standard, full])
    db.flush()
    months_ago = ctx["months_ago"]
    subs = [
        MealSubscription(tenant_id=ctx["users"]["tanvir"].id, plan=full, start_date=months_ago(2), status="active"),
        MealSubscription(tenant_id=ctx["users"]["arif"].id, plan=standard, start_date=months_ago(3), status="active"),
    ]
    for sub in subs:
        sub.subscribe()
    db.add_all(subs)
    db.flush()
    # a few skips in the last two months
    for offset in (3, 9, 17):
        day = months_ago(1) + timedelta(days=offset)
        db.add(MealSkip(subscription_id=subs[0].id, meal_date=day, meal_type="lunch"))
    db.add(MealSkip(subscription_id=subs[1].id, meal_date=months_ago(2) + timedelta(days=5), meal_type="dinner"))
