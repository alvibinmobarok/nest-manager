"""Controller for feature 20 - Complaints & Rule Violation Management (Md Ashfaqul Awal)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ManagerOrOwner, TenantOnly, get_current_user
from app.models.user import User
from app.schemas.complaint import (
    ComplaintCreate, ComplaintOut, ComplaintRating, ComplaintResponse, ViolationCreate, ViolationOut, ViolationPreview,
)
from app.services.complaint_service import ComplaintService
from app.services.violation_service import ViolationService

router = APIRouter(prefix="/api", tags=["complaints & violations"])


@router.get("/complaints", response_model=list[ComplaintOut])
def list_complaints(status: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc = ComplaintService(db)
    return [svc.to_out(c) for c in svc.list_for(user, status)]


@router.post("/complaints", response_model=ComplaintOut, status_code=201)
def submit(data: ComplaintCreate, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = ComplaintService(db)
    c = svc.submit(tenant, data)
    db.commit()
    return svc.to_out(c)


@router.post("/complaints/{complaint_id}/respond", response_model=ComplaintOut)
def respond(complaint_id: uuid.UUID, data: ComplaintResponse, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = ComplaintService(db)
    c = svc.respond(manager, complaint_id, data.response, data.resolve)
    db.commit()
    return svc.to_out(c)


@router.post("/complaints/{complaint_id}/rate", response_model=ComplaintOut)
def rate(complaint_id: uuid.UUID, data: ComplaintRating, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = ComplaintService(db)
    c = svc.rate(tenant, complaint_id, data.rating, data.feedback)
    db.commit()
    return svc.to_out(c)


@router.get("/violations", response_model=list[ViolationOut])
def list_violations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc = ViolationService(db)
    return [svc.to_out(v) for v in svc.list_for(user)]


@router.get("/violations/preview", response_model=ViolationPreview)
def preview(tenant_id: uuid.UUID, rule: str, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    return ViolationService(db).preview(manager, tenant_id, rule)


@router.post("/violations", response_model=ViolationOut, status_code=201)
def record(data: ViolationCreate, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = ViolationService(db)
    v, escalated = svc.record(manager, data)
    db.commit()
    return svc.to_out(v, escalated)
