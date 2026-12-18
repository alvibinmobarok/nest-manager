"""Demo complaints and rule violations (feature 20 - Md Ashfaqul Awal)."""

from datetime import timedelta

from app.core import timeutils
from app.models.complaint import Complaint, RuleViolation

ORDER = 52


def run(db, ctx) -> None:
    users, green = ctx["users"], ctx["properties"]["green"]
    manager = users["manager"]
    now = timeutils.utcnow()
    old = Complaint(tenant_id=users["sadia"].id, property_id=green.id, category="cleanliness", subject="Shared bathroom not cleaned",
                    description="The 1st-floor bathroom was not cleaned for three days.", status="closed", response="Cleaner now visits twice a day.",
                    responded_by_id=manager.id, responded_at=now - timedelta(days=12), resolved_at=now - timedelta(days=12), rating=4,
                    feedback="Much better now.")
    old.created_at = now - timedelta(days=14)
    stale = Complaint(tenant_id=users["tanvir"].id, property_id=green.id, category="noise", subject="Loud music after midnight",
                      description="Room 103 plays music after 1 AM on weekdays.", status="open")
    stale.created_at = now - timedelta(days=5)
    fresh = Complaint(tenant_id=users["arif"].id, property_id=green.id, category="facility", subject="Wi-Fi drops every evening",
                      description="Internet disconnects between 8 and 10 PM.", status="in_progress", response="ISP technician booked for Thursday.",
                      responded_by_id=manager.id, responded_at=now - timedelta(hours=20))
    db.add_all([old, stale, fresh])
    for days_back, number in ((20, 1), (6, 2)):
        db.add(RuleViolation(tenant_id=users["arif"].id, property_id=green.id, rule="Quiet hours after 11 PM", action="warning",
                             warning_number=number, occurred_on=timeutils.today() - timedelta(days=days_back), recorded_by_id=manager.id,
                             description="Loud music reported by neighbours."))
