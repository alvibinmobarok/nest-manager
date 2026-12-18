"""Demo room furniture and appliances (feature 10 - Alvi Bin Mobarok)."""

from decimal import Decimal

from app.models.asset import RoomAsset

ORDER = 32


def run(db, ctx) -> None:
    for (pkey, rnum), room in ctx["rooms"].items():
        if pkey == "hill":
            continue
        beds = room.capacity
        items = [("Bed frame", "furniture", beds, 6000), ("Mattress", "furniture", beds, 3500), ("Study table", "furniture", beds, 4500),
                 ("Chair", "furniture", beds, 1500), ("Wardrobe", "furniture", 1, 9000), ("Ceiling fan", "appliance", 1, 3200)]
        if "ac" in (room.amenities or []):
            items.append(("Air conditioner", "appliance", 1, 52000))
        for name, cat, qty, cost in items:
            condition = "damaged" if (rnum == "103" and name == "Ceiling fan") else "good"
            db.add(RoomAsset(room_id=room.id, name=name, category=cat, quantity=qty, unit_cost=Decimal(cost), condition=condition,
                             notes="Wobbles at high speed" if condition == "damaged" else None))
