"""Demo visiting rules, visitors and gate log (feature 19 - Md Ashfaqul Awal)."""

from datetime import time, timedelta

from app.core import timeutils
from app.models.visitor import VisitingRule, VisitorApproval, VisitorLog

ORDER = 50


def run(db, ctx) -> None:
    users, green = ctx["users"], ctx["properties"]["green"]
    db.add(VisitingRule(property_id=green.id, visiting_start=time(9, 0), visiting_end=time(21, 0), max_visitors_per_day=3,
                        overnight_allowed=True, overnight_requires_approval=True, max_overnight_per_month=2))
    today = timeutils.today()
    db.add(VisitorApproval(tenant_id=users["tanvir"].id, property_id=green.id, visitor_name="Abdur Rahman", visitor_phone="01711223344",
                           relation="Father", purpose="Bringing winter clothes", visit_date=today, expected_time=time(17, 0), status="approved"))
    db.add(VisitorApproval(tenant_id=users["sadia"].id, property_id=green.id, visitor_name="Rumana Chowdhury", visitor_phone="01922446688",
                           relation="Classmate", purpose="Group study", visit_date=today, expected_time=time(18, 30), status="approved"))
    db.add(VisitorApproval(tenant_id=users["arif"].id, property_id=green.id, visitor_name="Sajid Hasan", relation="Cousin",
                           purpose="Staying one night", visit_date=today + timedelta(days=2), overnight=True, status="pending"))
    gate = users["gate"]
    for days_back, tenant, name, start_h, end_h in ((1, "tanvir", "Shamim Reza", 15, 17), (2, "sadia", "Rumana Chowdhury", 18, 21), (3, "arif", "Nayeem Islam", 19, 22)):
        day = today - timedelta(days=days_back)
        visit = VisitorApproval(tenant_id=users[tenant].id, property_id=green.id, visitor_name=name, visit_date=day, status="completed")
        db.add(visit)
        db.flush()
        db.add(VisitorLog(approval_id=visit.id, property_id=green.id, tenant_id=users[tenant].id, visitor_name=name, recorded_by_id=gate.id,
                          entry_at=timeutils.local_datetime(day, time(start_h, 5)), exit_at=timeutils.local_datetime(day, time(end_h, 10)),
                          late_exit=end_h >= 21))
