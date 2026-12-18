"""Controller for feature 9 - Tenant Profiles & Document Management (Alvi Bin Mobarok)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ManagerOrOwner, TenantOnly, get_current_user
from app.models.user import User
from app.schemas.common import Reason
from app.schemas.tenant import DocumentCreate, DocumentOut, TenantListItem, TenantProfileOut, TenantProfileUpdate
from app.services.tenant_profile_service import TenantProfileService

router = APIRouter(prefix="/api", tags=["tenants"])


@router.get("/tenant-profile", response_model=TenantProfileOut)
def my_profile(tenant: User = TenantOnly, db: Session = Depends(get_db)):
    return TenantProfileService(db).profile(tenant.id)


@router.put("/tenant-profile", response_model=TenantProfileOut)
def update_my_profile(data: TenantProfileUpdate, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = TenantProfileService(db)
    svc.update_profile(tenant, data)
    db.commit()
    return svc.profile(tenant.id)


@router.post("/tenant-profile/documents", response_model=DocumentOut, status_code=201)
def add_document(data: DocumentCreate, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = TenantProfileService(db)
    doc = svc.add_document(tenant, data)
    db.commit()
    return svc.doc_out(doc)


@router.delete("/tenant-profile/documents/{doc_id}", status_code=204)
def delete_document(doc_id: uuid.UUID, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    TenantProfileService(db).delete_document(tenant, doc_id)
    db.commit()


@router.get("/tenants", response_model=list[TenantListItem])
def list_tenants(q: str | None = None, verification: str | None = None, _m: User = ManagerOrOwner, db: Session = Depends(get_db)):
    return TenantProfileService(db).list_tenants(q, verification)


@router.get("/tenants/{tenant_id}", response_model=TenantProfileOut)
def tenant_profile(tenant_id: uuid.UUID, _m: User = ManagerOrOwner, db: Session = Depends(get_db)):
    return TenantProfileService(db).profile(tenant_id)


@router.post("/tenant-documents/{doc_id}/verify", response_model=DocumentOut)
def verify_document(doc_id: uuid.UUID, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = TenantProfileService(db)
    doc = svc.verify(manager, doc_id)
    db.commit()
    return svc.doc_out(doc)


@router.post("/tenant-documents/{doc_id}/reject", response_model=DocumentOut)
def reject_document(doc_id: uuid.UUID, data: Reason, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = TenantProfileService(db)
    doc = svc.reject(manager, doc_id, data.reason)
    db.commit()
    return svc.doc_out(doc)


@router.get("/tenant-documents/{doc_id}/url")
def document_url(doc_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"url": TenantProfileService(db).document_url(user, doc_id)}
