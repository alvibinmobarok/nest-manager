"""Feature 19 - Visitor Pre-Approval & Gate Entry Log (Md Ashfaqul Awal).

Tenants register expected visitors in advance and receive a 6-character pass code. The
property's visiting rules are enforced: visiting hours, a daily visitor limit, and
overnight stays (allowed or not, manager approval, a monthly limit). The gatekeeper's
screen lists today's approved visitors; check-in is refused outside visiting hours unless
an overnight stay was approved, and check-out after hours is flagged as a late exit.
The tenant is notified the moment their visitor arrives.
"""

import uuid
from datetime import date, time

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core import events, timeutils
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.core.permissions import ensure_can_manage, managed_property_ids
from app.core.scheduler import scheduled_job
from app.models.user import User
from app.models.visitor import VisitingRule, VisitorApproval, VisitorLog
from app.schemas.visitor import VisitingRuleIn, VisitorCreate
from app.services.allocation_service import AllocationService

ACTIVE = ("pending", "approved", "checked_in")


class VisitorService:
    def __init__(self, db: Session):
        self.db = db

    # ---- rules -----------------------------------------------------------------------
    def rules(self, property_id: uuid.UUID) -> VisitingRule:
        rule = self.db.scalar(select(VisitingRule).where(VisitingRule.property_id == property_id))
        if rule is None:
            rule = VisitingRule(property_id=property_id, visiting_start=time(9, 0), visiting_end=time(21, 0), max_visitors_per_day=3,
                                overnight_allowed=False, overnight_requires_approval=True, max_overnight_per_month=2)
        return rule

    def set_rules(self, manager: User, property_id: uuid.UUID, data: VisitingRuleIn) -> VisitingRule:
        ensure_can_manage(self.db, manager, property_id)
        rule = self.db.scalar(select(VisitingRule).where(VisitingRule.property_id == property_id))
        if rule is None:
            rule = VisitingRule(property_id=property_id)
            self.db.add(rule)
        for key, value in data.model_dump().items():
            setattr(rule, key, value)
        self.db.flush()
        return rule

    # ---- tenant ----------------------------------------------------------------------
    def register(self, tenant: User, data: VisitorCreate) -> VisitorApproval:
        if tenant.role != "tenant":
            raise Forbidden("Only tenants register visitors.")
        today = timeutils.today()
        if data.visit_date < today:
            raise BadRequest("The visit date cannot be in the past.")
        if (data.visit_date - today).days > 30:
            raise BadRequest("Visitors can be registered up to 30 days ahead.")
        stay = AllocationService(self.db).current_for_tenant(tenant.id, on=data.visit_date, include_upcoming=False)
        if stay is None:
            raise BadRequest("You can only register visitors on days you live in the property.")
        property_id = stay.bed.room.property_id
        rule = self.rules(property_id)
        if data.expected_time is not None and not data.overnight and not rule.within_hours(data.expected_time):
            raise BadRequest(f"Visiting hours are {rule.visiting_start.strftime('%I:%M %p')} to {rule.visiting_end.strftime('%I:%M %p')}.")
        same_day = self.db.scalar(select(func.count(VisitorApproval.id)).where(
            VisitorApproval.tenant_id == tenant.id, VisitorApproval.visit_date == data.visit_date,
            VisitorApproval.status.in_(ACTIVE + ("completed",)),
        ))
        if same_day >= rule.max_visitors_per_day:
            raise Conflict(f"You can have at most {rule.max_visitors_per_day} visitors per day.")
        needs_manager = False
        if data.overnight:
            if not rule.overnight_allowed:
                raise BadRequest("Overnight stays are not allowed in this property.")
            first, nxt = timeutils.month_bounds(data.visit_date)
            used = self.db.scalar(select(func.count(VisitorApproval.id)).where(
                VisitorApproval.tenant_id == tenant.id, VisitorApproval.overnight.is_(True),
                VisitorApproval.visit_date >= first, VisitorApproval.visit_date < nxt,
                VisitorApproval.status.in_(ACTIVE + ("completed",)),
            ))
            if used >= rule.max_overnight_per_month:
                raise Conflict(f"You have used all {rule.max_overnight_per_month} overnight stays this month.")
            needs_manager = rule.overnight_requires_approval
        visit = VisitorApproval(
            tenant_id=tenant.id, property_id=property_id, visitor_name=data.visitor_name.strip(), visitor_phone=data.visitor_phone,
            relation=data.relation, purpose=data.purpose, visit_date=data.visit_date, expected_time=data.expected_time,
            overnight=data.overnight, pass_code=self._unique_code(property_id, data.visit_date),
        )
        visit.request_approval(needs_manager)
        self.db.add(visit)
        self.db.flush()
        if needs_manager:
            events.announce(
                self.db, "visitor.overnight_requested", title="Overnight guest request",
                message=f"{tenant.full_name} asks to host {visit.visitor_name} overnight on {visit.visit_date}.",
                audience={"roles": ["manager"], "property_id": property_id}, link="/visitors", category="visitor", actor_id=tenant.id,
            )
        return visit

    def cancel(self, tenant: User, visit_id: uuid.UUID) -> VisitorApproval:
        visit = self.db.get(VisitorApproval, visit_id)
        if visit is None or visit.tenant_id != tenant.id:
            raise NotFound("Visit not found.")
        visit.cancel()
        self.db.flush()
        return visit

    def decide(self, manager: User, visit_id: uuid.UUID, approve: bool, note: str | None) -> VisitorApproval:
        visit = self._managed(manager, visit_id)
        if approve:
            visit.approve(manager.id, note)
        else:
            if not note:
                raise BadRequest("Give a reason when rejecting.")
            visit.reject(manager.id, note)
        self.db.flush()
        events.announce(
            self.db, "visitor.decided", title="Overnight guest " + ("approved" if approve else "not approved"),
            message=f"Your request for {visit.visitor_name} on {visit.visit_date} was {'approved' if approve else 'rejected'}"
                    + (f": {note}" if note else "."),
            recipients=[visit.tenant_id], link="/visitors", category="visitor", actor_id=manager.id,
        )
        return visit

    def list_for(self, user: User, day: date | None = None, status: str | None = None) -> list[VisitorApproval]:
        stmt = select(VisitorApproval).order_by(VisitorApproval.visit_date.desc(), VisitorApproval.created_at.desc())
        if user.role == "tenant":
            stmt = stmt.where(VisitorApproval.tenant_id == user.id)
        else:
            ids = managed_property_ids(self.db, user)
            if ids is not None:
                stmt = stmt.where(VisitorApproval.property_id.in_(ids))
        if day:
            stmt = stmt.where(VisitorApproval.visit_date == day)
        if status:
            stmt = stmt.where(VisitorApproval.status == status)
        return list(self.db.scalars(stmt))

    # ---- gatekeeper ------------------------------------------------------------------
    def _gate_scope(self, gate: User) -> list[uuid.UUID] | None:
        if gate.role not in ("gatekeeper", "manager", "owner"):
            raise Forbidden("Only the gate can do this.")
        return managed_property_ids(self.db, gate)

    def gate_list(self, gate: User, search: str | None = None) -> list[VisitorApproval]:
        today = timeutils.today()
        stmt = select(VisitorApproval).where(
            or_(
                (VisitorApproval.visit_date == today) & VisitorApproval.status.in_(("approved", "checked_in")),
                VisitorApproval.status == "checked_in",  # overnight guests from yesterday still inside
            )
        ).order_by(VisitorApproval.expected_time, VisitorApproval.visitor_name)
        ids = self._gate_scope(gate)
        if ids is not None:
            stmt = stmt.where(VisitorApproval.property_id.in_(ids))
        rows = list(self.db.scalars(stmt))
        if search:
            s = search.strip().lower()
            rows = [v for v in rows if s in v.visitor_name.lower() or s in (v.visitor_phone or "") or s == v.pass_code.lower()]
        return rows

    def find_by_code(self, gate: User, code: str) -> VisitorApproval:
        code = code.strip().upper()
        matches = [v for v in self.gate_list(gate) if v.pass_code == code]
        if not matches:
            raise NotFound("No approved visitor with this pass code today.")
        return matches[0]

    def check_in(self, gate: User, visit_id: uuid.UUID) -> VisitorLog:
        visit = self._at_gate(gate, visit_id)
        if visit.status != "approved":
            raise Conflict(f"This visit is {visit.status}.")
        if visit.visit_date != timeutils.today():
            raise Conflict("This pass is for another day.")
        rule = self.rules(visit.property_id)
        now_local = timeutils.local_now().time()
        if not visit.overnight and not rule.within_hours(now_local):
            raise Conflict(f"Outside visiting hours ({rule.visiting_start.strftime('%I:%M %p')} - {rule.visiting_end.strftime('%I:%M %p')}).")
        log = VisitorLog(approval_id=visit.id, property_id=visit.property_id, tenant_id=visit.tenant_id, visitor_name=visit.visitor_name,
                         visitor_phone=visit.visitor_phone, recorded_by_id=gate.id, entry_at=timeutils.utcnow())
        log.check_in()
        visit.status = "checked_in"
        self.db.add(log)
        self.db.flush()
        events.announce(
            self.db, "visitor.arrived", title="Your visitor has arrived",
            message=f"{visit.visitor_name} checked in at the gate at {timeutils.local_now().strftime('%I:%M %p')}.",
            recipients=[visit.tenant_id], link="/visitors", category="visitor", priority="high", actor_id=gate.id,
        )
        return log

    def check_out(self, gate: User, visit_id: uuid.UUID) -> VisitorLog:
        visit = self._at_gate(gate, visit_id)
        if visit.status != "checked_in":
            raise Conflict("This visitor is not inside.")
        log = self.db.scalar(select(VisitorLog).where(VisitorLog.approval_id == visit.id, VisitorLog.exit_at.is_(None)))
        rule = self.rules(visit.property_id)
        now_local = timeutils.local_now()
        late = (not visit.overnight) and (now_local.time() > rule.visiting_end or now_local.date() > visit.visit_date)
        log.check_out(late)
        visit.status = "completed"
        self.db.flush()
        if late:
            events.announce(
                self.db, "visitor.late_exit", title="Visitor left after visiting hours",
                message=f"{visit.visitor_name} (guest of {visit.tenant.full_name}) left at {now_local.strftime('%I:%M %p')}.",
                audience={"roles": ["manager"], "property_id": visit.property_id}, link="/visitors?tab=log", category="visitor",
            )
        return log

    def logs(self, user: User, day: date | None = None, property_id: uuid.UUID | None = None) -> list[VisitorLog]:
        stmt = select(VisitorLog).order_by(VisitorLog.entry_at.desc())
        if user.role == "tenant":
            stmt = stmt.where(VisitorLog.tenant_id == user.id)
        else:
            ids = managed_property_ids(self.db, user)
            if ids is not None:
                stmt = stmt.where(VisitorLog.property_id.in_(ids))
        if property_id:
            stmt = stmt.where(VisitorLog.property_id == property_id)
        rows = list(self.db.scalars(stmt.limit(500)))
        if day:
            rows = [r for r in rows if timeutils.to_local(r.entry_at).date() == day]
        return rows

    def expire_old(self) -> int:
        today = timeutils.today()
        rows = list(self.db.scalars(select(VisitorApproval).where(VisitorApproval.status.in_(("approved", "pending")), VisitorApproval.visit_date < today)))
        for v in rows:
            v.status = "expired"
        self.db.flush()
        return len(rows)

    # ---- helpers -----------------------------------------------------------------
    def _unique_code(self, property_id: uuid.UUID, day: date) -> str:
        from app.models.visitor import new_pass_code

        for _ in range(20):
            code = new_pass_code()
            if not self.db.scalar(select(VisitorApproval.id).where(VisitorApproval.property_id == property_id, VisitorApproval.visit_date == day, VisitorApproval.pass_code == code)):
                return code
        raise Conflict("Could not create a pass code; try again.")

    def _managed(self, manager: User, visit_id: uuid.UUID) -> VisitorApproval:
        visit = self.db.get(VisitorApproval, visit_id)
        if visit is None:
            raise NotFound("Visit not found.")
        ensure_can_manage(self.db, manager, visit.property_id)
        return visit

    def _at_gate(self, gate: User, visit_id: uuid.UUID) -> VisitorApproval:
        visit = self.db.get(VisitorApproval, visit_id)
        if visit is None:
            raise NotFound("Visit not found.")
        ids = self._gate_scope(gate)
        if ids is not None and visit.property_id not in ids:
            raise Forbidden("This visitor is for another property.")
        return visit

    def to_out(self, v: VisitorApproval) -> dict:
        stay = AllocationService(self.db).current_for_tenant(v.tenant_id, on=v.visit_date)
        log = self.db.scalar(select(VisitorLog).where(VisitorLog.approval_id == v.id).order_by(VisitorLog.entry_at.desc()))
        return {
            "id": v.id, "tenant": v.tenant, "property_id": v.property_id, "visitor_name": v.visitor_name, "visitor_phone": v.visitor_phone,
            "relation": v.relation, "purpose": v.purpose, "visit_date": v.visit_date, "expected_time": v.expected_time,
            "overnight": v.overnight, "status": v.status, "pass_code": v.pass_code, "decision_note": v.decision_note,
            "created_at": v.created_at, "room_label": stay.bed.label if stay else None,
            "entry_at": log.entry_at if log else None, "exit_at": log.exit_at if log else None,
        }

    def log_out(self, log: VisitorLog) -> dict:
        recorder = self.db.get(User, log.recorded_by_id) if log.recorded_by_id else None
        return {
            "id": log.id, "visitor_name": log.visitor_name, "visitor_phone": log.visitor_phone, "tenant": log.tenant,
            "property_id": log.property_id, "entry_at": log.entry_at, "exit_at": log.exit_at, "late_exit": log.late_exit,
            "note": log.note, "recorded_by": recorder.full_name if recorder else None,
        }


@scheduled_job("visitors.expire_passes", "Expire visitor passes for past days", hour=0, minute=10)
def expire_passes_job(db: Session) -> dict:
    return {"expired": VisitorService(db).expire_old()}
