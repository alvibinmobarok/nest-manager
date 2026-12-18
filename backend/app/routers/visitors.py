"""Controller for feature 19 - Visitor Pre-Approval & Gate Entry Log (Md Ashfaqul Awal)."""

import uuid
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ManagerOrOwner, TenantOnly, get_current_user, require_roles
from app.models.user import User
from app.schemas.visitor import Decision, GateLookup, VisitingRuleIn, VisitingRuleOut, VisitorCreate, VisitorLogOut, VisitorOut
from app.services.visitor_service import VisitorService

router = APIRouter(prefix="/api", tags=["visitors"])
Gate = Depends(require_roles("gatekeeper", "manager", "owner"))


@router.get("/visitors", response_model=list[VisitorOut])
def list_visits(day: date | None = None, status: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc = VisitorService(db)
    return [svc.to_out(v) for v in svc.list_for(user, day, status)]


@router.post("/visitors", response_model=VisitorOut, status_code=201)
def register(data: VisitorCreate, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = VisitorService(db)
    visit = svc.register(tenant, data)
    db.commit()
    return svc.to_out(visit)


@router.post("/visitors/{visit_id}/cancel", response_model=VisitorOut)
def cancel(visit_id: uuid.UUID, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = VisitorService(db)
    visit = svc.cancel(tenant, visit_id)
    db.commit()
    return svc.to_out(visit)


@router.post("/visitors/{visit_id}/decision", response_model=VisitorOut)
def decide(visit_id: uuid.UUID, data: Decision, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = VisitorService(db)
    visit = svc.decide(manager, visit_id, data.approve, data.note)
    db.commit()
    return svc.to_out(visit)


@router.get("/visiting-rules/{property_id}", response_model=VisitingRuleOut)
def get_rules(property_id: uuid.UUID, _user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return VisitorService(db).rules(property_id)


@router.put("/visiting-rules/{property_id}", response_model=VisitingRuleOut)
def set_rules(property_id: uuid.UUID, data: VisitingRuleIn, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    rule = VisitorService(db).set_rules(manager, property_id, data)
    db.commit()
    return rule


@router.get("/gate/visitors", response_model=list[VisitorOut])
def gate_list(q: str | None = None, gate: User = Gate, db: Session = Depends(get_db)):
    svc = VisitorService(db)
    return [svc.to_out(v) for v in svc.gate_list(gate, q)]


@router.post("/gate/lookup", response_model=VisitorOut)
def gate_lookup(data: GateLookup, gate: User = Gate, db: Session = Depends(get_db)):
    svc = VisitorService(db)
    return svc.to_out(svc.find_by_code(gate, data.code))


@router.post("/gate/visitors/{visit_id}/check-in", response_model=VisitorLogOut)
def gate_check_in(visit_id: uuid.UUID, gate: User = Gate, db: Session = Depends(get_db)):
    svc = VisitorService(db)
    log = svc.check_in(gate, visit_id)
    db.commit()
    return svc.log_out(log)


@router.post("/gate/visitors/{visit_id}/check-out", response_model=VisitorLogOut)
def gate_check_out(visit_id: uuid.UUID, gate: User = Gate, db: Session = Depends(get_db)):
    svc = VisitorService(db)
    log = svc.check_out(gate, visit_id)
    db.commit()
    return svc.log_out(log)


@router.get("/visitor-logs", response_model=list[VisitorLogOut])
def visitor_logs(day: date | None = None, property_id: uuid.UUID | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc = VisitorService(db)
    return [svc.log_out(log) for log in svc.logs(user, day, property_id)]
