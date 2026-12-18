"""Feature 20 (part 1) - Complaint Handling (Md Ashfaqul Awal).

Tenants file complaints by category. Managers respond (in progress) or resolve them; the
tenant rates the outcome, which closes the complaint. A job escalates complaints that stay
unresolved longer than COMPLAINT_ESCALATION_DAYS and alerts the owner.
"""

import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import events, timeutils
from app.core.config import settings
from app.core.errors import BadRequest, Forbidden, NotFound
from app.core.permissions import ensure_can_manage, managed_property_ids
from app.core.scheduler import scheduled_job
from app.models.complaint import Complaint
from app.models.property import Property
from app.models.user import User
from app.schemas.complaint import ComplaintCreate
from app.services.allocation_service import AllocationService


class ComplaintService:
    def __init__(self, db: Session):
        self.db = db

    def submit(self, tenant: User, data: ComplaintCreate) -> Complaint:
        if tenant.role != "tenant":
            raise Forbidden("Only tenants file complaints.")
        stay = AllocationService(self.db).current_for_tenant(tenant.id)
        if stay is None:
            raise BadRequest("You need a current stay to file a complaint.")
        complaint = Complaint(tenant_id=tenant.id, property_id=stay.bed.room.property_id, category=data.category,
                              subject=data.subject.strip(), description=data.description.strip())
        complaint.submit()
        self.db.add(complaint)
        self.db.flush()
        events.announce(
            self.db, "complaint.submitted", title=f"New complaint: {complaint.subject}",
            message=f"{tenant.full_name} filed a {complaint.category} complaint.",
            audience={"roles": ["manager"], "property_id": complaint.property_id}, link="/complaints", category="complaint",
            actor_id=tenant.id,
        )
        return complaint

    def list_for(self, user: User, status: str | None = None) -> list[Complaint]:
        stmt = select(Complaint).order_by(Complaint.created_at.desc())
        if user.role == "tenant":
            stmt = stmt.where(Complaint.tenant_id == user.id)
        elif user.role in ("owner", "manager"):
            ids = managed_property_ids(self.db, user)
            if ids is not None:
                stmt = stmt.where(Complaint.property_id.in_(ids))
        else:
            raise Forbidden("Not allowed.")
        if status == "escalated":
            stmt = stmt.where(Complaint.escalated.is_(True), Complaint.status.in_(("open", "in_progress")))
        elif status:
            stmt = stmt.where(Complaint.status == status)
        return list(self.db.scalars(stmt))

    def respond(self, manager: User, complaint_id: uuid.UUID, response: str, resolve: bool) -> Complaint:
        complaint = self.db.get(Complaint, complaint_id)
        if complaint is None:
            raise NotFound("Complaint not found.")
        ensure_can_manage(self.db, manager, complaint.property_id)
        complaint.respond(manager.id, response.strip(), resolve)
        self.db.flush()
        events.announce(
            self.db, "complaint.updated", title="Complaint " + ("resolved" if resolve else "update"),
            message=f"'{complaint.subject}': {complaint.response}" + (" Please rate how it was handled." if resolve else ""),
            recipients=[complaint.tenant_id], link="/complaints", category="complaint", actor_id=manager.id,
        )
        return complaint

    def rate(self, tenant: User, complaint_id: uuid.UUID, rating: int, feedback: str | None) -> Complaint:
        complaint = self.db.get(Complaint, complaint_id)
        if complaint is None or complaint.tenant_id != tenant.id:
            raise NotFound("Complaint not found.")
        complaint.rate(rating, feedback)
        self.db.flush()
        return complaint

    def escalate_overdue(self) -> int:
        cutoff = timeutils.utcnow() - timedelta(days=settings.complaint_escalation_days)
        rows = list(self.db.scalars(select(Complaint).where(
            Complaint.status.in_(("open", "in_progress")), Complaint.escalated.is_(False), Complaint.created_at < cutoff,
        )))
        for c in rows:
            c.escalate()
            events.announce(
                self.db, "complaint.escalated", title="Complaint escalated",
                message=f"'{c.subject}' from {c.tenant.full_name} has been unresolved for more than {settings.complaint_escalation_days} days.",
                audience={"roles": ["owner", "manager"], "property_id": c.property_id}, link="/complaints?status=escalated",
                category="complaint", priority="high", dedupe_key=f"complaint-esc-{c.id}",
            )
        self.db.flush()
        return len(rows)

    def to_out(self, c: Complaint) -> dict:
        prop = self.db.get(Property, c.property_id)
        return {
            "id": c.id, "tenant": c.tenant, "property_id": c.property_id, "property_name": prop.name if prop else "", "category": c.category,
            "subject": c.subject, "description": c.description, "status": c.status, "response": c.response,
            "responded_at": c.responded_at, "escalated": c.escalated, "escalated_at": c.escalated_at, "resolved_at": c.resolved_at,
            "rating": c.rating, "feedback": c.feedback, "created_at": c.created_at,
            "age_days": (timeutils.utcnow() - c.created_at).days,
        }


@scheduled_job("complaints.escalate", "Escalate complaints that stay unresolved too long", minute=30)
def escalate_job(db: Session) -> dict:
    return {"escalated": ComplaintService(db).escalate_overdue()}
