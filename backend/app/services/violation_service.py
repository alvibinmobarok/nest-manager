"""Feature 20 (part 2) - Hostel Rules & Violation Tracking (Md Ashfaqul Awal).

Managers record violations of house rules. Penalties escalate: after
WARNINGS_BEFORE_FINE warnings for the same rule, the next violation automatically becomes
a fine. Fines are added to the tenant's next monthly bill through the billing charge
registry (this module never imports billing), and are marked as billed so they are
charged exactly once.
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import events, timeutils
from app.core.config import settings
from app.core.errors import BadRequest, Forbidden, NotFound
from app.core.permissions import ensure_can_manage, managed_property_ids
from app.core.registry import Charge, register_charge_provider
from app.models.base import money
from app.models.complaint import RuleViolation
from app.models.property import Property
from app.models.user import Tenant, User
from app.schemas.complaint import ViolationCreate
from app.services.allocation_service import AllocationService


class ViolationService:
    def __init__(self, db: Session):
        self.db = db

    def previous_warnings(self, tenant_id: uuid.UUID, rule: str) -> int:
        return self.db.scalar(select(func.count(RuleViolation.id)).where(
            RuleViolation.tenant_id == tenant_id, func.lower(RuleViolation.rule) == rule.strip().lower(),
        )) or 0

    def preview(self, manager: User, tenant_id: uuid.UUID, rule: str) -> dict:
        if manager.role not in ("owner", "manager"):
            raise Forbidden("Not allowed.")
        prev = self.previous_warnings(tenant_id, rule)
        forced = prev >= settings.warnings_before_fine
        return {"previous_warnings": prev, "next_action": "fine" if forced else "warning",
                "suggested_fine": money(settings.default_violation_fine * (1 + max(0, prev - settings.warnings_before_fine)))}

    def record(self, manager: User, data: ViolationCreate) -> tuple[RuleViolation, bool]:
        tenant = self.db.get(User, data.tenant_id)
        if not isinstance(tenant, Tenant):
            raise NotFound("Tenant not found.")
        if data.occurred_on > timeutils.today():
            raise BadRequest("The date cannot be in the future.")
        stay = AllocationService(self.db).current_for_tenant(tenant.id, on=data.occurred_on, include_upcoming=False)
        if stay is None:
            raise BadRequest("This tenant did not live in a property on that date.")
        property_id = stay.bed.room.property_id
        ensure_can_manage(self.db, manager, property_id)
        prev = self.previous_warnings(tenant.id, data.rule)
        violation = RuleViolation(tenant_id=tenant.id, property_id=property_id, rule=data.rule.strip(), description=data.description,
                                  occurred_on=data.occurred_on, recorded_by_id=manager.id)
        escalated = data.action == "warning" and prev >= settings.warnings_before_fine
        if data.action == "fine" or escalated:
            default = settings.default_violation_fine * (1 + max(0, prev - settings.warnings_before_fine))
            violation.impose_fine(money(data.fine_amount or default), prev + 1)
        else:
            violation.issue_warning(prev + 1)
        self.db.add(violation)
        self.db.flush()
        cur = settings.currency.upper()
        text = (f"Fine of {cur} {violation.fine_amount:,.2f} for breaking the rule '{violation.rule}' on {violation.occurred_on}. It will be added to your next bill."
                if violation.action == "fine" else
                f"Warning {violation.warning_number} for breaking the rule '{violation.rule}' on {violation.occurred_on}. "
                f"After {settings.warnings_before_fine} warnings the next one is a fine.")
        events.announce(self.db, "violation.recorded", title="House rule violation", message=text, recipients=[tenant.id],
                        link="/violations", category="complaint", priority="high", actor_id=manager.id)
        return violation, escalated

    def list_for(self, user: User) -> list[RuleViolation]:
        stmt = select(RuleViolation).order_by(RuleViolation.occurred_on.desc(), RuleViolation.created_at.desc())
        if user.role == "tenant":
            stmt = stmt.where(RuleViolation.tenant_id == user.id)
        elif user.role in ("owner", "manager"):
            ids = managed_property_ids(self.db, user)
            if ids is not None:
                stmt = stmt.where(RuleViolation.property_id.in_(ids))
        else:
            raise Forbidden("Not allowed.")
        return list(self.db.scalars(stmt))

    def to_out(self, v: RuleViolation, escalated: bool = False) -> dict:
        prop = self.db.get(Property, v.property_id)
        return {
            "id": v.id, "tenant": v.tenant, "property_id": v.property_id, "property_name": prop.name if prop else "", "rule": v.rule,
            "description": v.description, "occurred_on": v.occurred_on, "action": v.action, "fine_amount": v.fine_amount,
            "warning_number": v.warning_number, "escalated_to_fine": escalated, "billed": v.billed_invoice_id is not None,
            "created_at": v.created_at,
        }


@register_charge_provider("fines")
def unbilled_fines(db: Session, tenant_id: uuid.UUID, period_start: date, period_end: date) -> list[Charge]:
    """Billing hook: every fine not billed yet (up to the end of the billed month)."""
    rows = db.scalars(select(RuleViolation).where(
        RuleViolation.tenant_id == tenant_id, RuleViolation.action == "fine", RuleViolation.billed_invoice_id.is_(None),
        RuleViolation.occurred_on < period_end,
    ))
    charges = []
    for v in rows:
        def mark(db_: Session, invoice_id: uuid.UUID, vid: uuid.UUID = v.id) -> None:
            row = db_.get(RuleViolation, vid)
            row.billed_invoice_id, row.billed_at = invoice_id, timeutils.utcnow()

        charges.append(Charge(category="fine", description=f"Fine: {v.rule} ({v.occurred_on.strftime('%d %b')})",
                              amount=Decimal(v.fine_amount), source_type="rule_violation", source_id=str(v.id), on_billed=mark))
    return charges
