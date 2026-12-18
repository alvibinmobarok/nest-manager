"""Feature 9 - Tenant Profiles & Document Management (Alvi Bin Mobarok).

Tenants keep personal details (NID, guardian and emergency contacts, ...) and upload
documents (NID scan, student ID, photo, ...). Managers verify or reject each document
with a reason. A profile completeness score shows what is still missing; it feeds the
manager's booking decision.
"""

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core import events
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.core.storage import file_url, get_storage, validate_user_path
from app.core.config import settings
from app.models.tenant_document import TenantDocument
from app.models.user import Tenant, User
from app.schemas.tenant import DocumentCreate, TenantProfileUpdate
from app.services.allocation_service import AllocationService

PROFILE_FIELDS = {
    "phone": "Mobile number",
    "guardian_name": "Guardian name",
    "guardian_contact": "Guardian contact",
    "emergency_contact": "Emergency contact",
    "nid_number": "NID number",
    "date_of_birth": "Date of birth",
    "permanent_address": "Permanent address",
}
BUCKET = "tenant-documents"


class TenantProfileService:
    def __init__(self, db: Session):
        self.db = db

    def _tenant(self, tenant_id: uuid.UUID) -> Tenant:
        tenant = self.db.get(User, tenant_id)
        if not isinstance(tenant, Tenant):
            raise NotFound("Tenant not found.")
        return tenant

    def documents(self, tenant_id: uuid.UUID) -> list[TenantDocument]:
        return list(self.db.scalars(select(TenantDocument).where(TenantDocument.tenant_id == tenant_id).order_by(TenantDocument.created_at.desc())))

    def completeness(self, tenant: Tenant, docs: list[TenantDocument] | None = None) -> tuple[int, list[str], bool]:
        """(percent, missing items, identity verified?) - 7 profile fields + a verified ID document."""
        docs = self.documents(tenant.id) if docs is None else docs
        missing = [label for field, label in PROFILE_FIELDS.items() if not getattr(tenant, field)]
        verified = any(d.status == "verified" and d.document_type in ("nid", "passport", "birth_certificate", "student_id") for d in docs)
        if not verified:
            missing.append("Verified ID document")
        total = len(PROFILE_FIELDS) + 1
        return round((total - len(missing)) * 100 / total), missing, verified

    def profile(self, tenant_id: uuid.UUID, include_urls: bool = True) -> dict:
        tenant = self._tenant(tenant_id)
        docs = self.documents(tenant.id)
        pct, missing, verified = self.completeness(tenant, docs)
        stays = [
            {"allocation_id": a.id, "bed_label": a.bed.label, "property_name": a.bed.room.property.name, "start_date": a.start_date,
             "end_date": a.end_date, "status": a.status, "monthly_rent": a.monthly_rent}
            for a in AllocationService(self.db).tenant_allocations(tenant.id)
        ]
        return {
            "id": tenant.id, "email": tenant.email, "full_name": tenant.full_name, "phone": tenant.phone,
            "guardian_name": tenant.guardian_name, "guardian_contact": tenant.guardian_contact,
            "emergency_contact": tenant.emergency_contact, "nid_number": tenant.nid_number,
            "date_of_birth": tenant.date_of_birth, "occupation": tenant.occupation, "institution": tenant.institution,
            "permanent_address": tenant.permanent_address, "is_active": tenant.is_active,
            "completeness": pct, "missing": missing, "verified": verified,
            "documents": [self.doc_out(d, include_urls) for d in docs], "stays": stays,
        }

    def update_profile(self, tenant: User, data: TenantProfileUpdate) -> Tenant:
        if not isinstance(tenant, Tenant):
            raise Forbidden("Only tenants have a tenant profile.")
        for key, value in data.model_dump(exclude_unset=True).items():
            if key == "full_name" and not value:
                continue
            setattr(tenant, key, value)
        self.db.flush()
        return tenant

    def add_document(self, tenant: User, data: DocumentCreate) -> TenantDocument:
        if not isinstance(tenant, Tenant):
            raise Forbidden("Only tenants upload documents here.")
        path = validate_user_path(BUCKET, data.path, tenant.id)
        if settings.storage_backend == "local" and not get_storage().exists(BUCKET, path):
            raise BadRequest("The file was not found in storage. Upload it again.")
        doc = TenantDocument(
            tenant_id=tenant.id, document_type=data.document_type, file_name=data.file_name[:150],
            content_type=data.content_type, storage_path=path,
        )
        doc.request_verification()
        self.db.add(doc)
        self.db.flush()
        events.announce(
            self.db, "document.uploaded", title="Document waiting for verification",
            message=f"{tenant.full_name} uploaded a {data.document_type.replace('_', ' ')} document.",
            audience={"roles": ["manager", "owner"]}, link=f"/tenants/{tenant.id}", category="tenant", actor_id=tenant.id,
            dedupe_key=f"doc-{doc.id}",
        )
        return doc

    def delete_document(self, tenant: User, doc_id: uuid.UUID) -> None:
        doc = self.db.get(TenantDocument, doc_id)
        if doc is None or doc.tenant_id != tenant.id:
            raise NotFound("Document not found.")
        if doc.status == "verified":
            raise Conflict("Verified documents cannot be deleted. Ask the manager.")
        self.db.delete(doc)
        self.db.flush()

    def verify(self, manager: User, doc_id: uuid.UUID) -> TenantDocument:
        doc = self._doc(doc_id)
        doc.mark_verified(manager.id)
        self.db.flush()
        events.announce(
            self.db, "document.verified", title="Document verified",
            message=f"Your {doc.document_type.replace('_', ' ')} document was verified.",
            recipients=[doc.tenant_id], link="/profile/tenant", category="tenant", actor_id=manager.id,
        )
        return doc

    def reject(self, manager: User, doc_id: uuid.UUID, reason: str) -> TenantDocument:
        doc = self._doc(doc_id)
        doc.mark_rejected(manager.id, reason.strip())
        self.db.flush()
        events.announce(
            self.db, "document.rejected", title="Document needs attention",
            message=f"Your {doc.document_type.replace('_', ' ')} document was rejected: {doc.rejection_reason}",
            recipients=[doc.tenant_id], link="/profile/tenant", category="tenant", priority="high", actor_id=manager.id,
        )
        return doc

    def document_url(self, user: User, doc_id: uuid.UUID) -> str | None:
        doc = self._doc(doc_id)
        if user.role == "tenant" and doc.tenant_id != user.id:
            raise NotFound("Document not found.")
        if user.role not in ("tenant", "owner", "manager"):
            raise Forbidden("Not allowed.")
        return file_url(BUCKET, doc.storage_path, expires_in=600)

    def list_tenants(self, q: str | None = None, verification: str | None = None) -> list[dict]:
        stmt = select(Tenant).order_by(Tenant.full_name)
        if q:
            like = f"%{q.lower()}%"
            stmt = stmt.where(or_(func.lower(Tenant.full_name).like(like), func.lower(Tenant.email).like(like), Tenant.phone.like(like)))
        out = []
        allocations = AllocationService(self.db)
        for tenant in self.db.scalars(stmt):
            docs = self.documents(tenant.id)
            pct, _missing, verified = self.completeness(tenant, docs)
            pending = sum(1 for d in docs if d.status == "pending")
            if verification == "pending" and not pending:
                continue
            if verification == "verified" and not verified:
                continue
            if verification == "unverified" and verified:
                continue
            stay = allocations.current_for_tenant(tenant.id)
            out.append({
                "id": tenant.id, "full_name": tenant.full_name, "email": tenant.email, "phone": tenant.phone,
                "completeness": pct, "verified": verified, "pending_documents": pending,
                "current_stay": f"{stay.bed.label} ({stay.bed.room.property.name})" if stay else None,
            })
        return out

    def _doc(self, doc_id: uuid.UUID) -> TenantDocument:
        doc = self.db.get(TenantDocument, doc_id)
        if doc is None:
            raise NotFound("Document not found.")
        return doc

    @staticmethod
    def doc_out(doc: TenantDocument, include_url: bool = True) -> dict:
        return {
            "id": doc.id, "document_type": doc.document_type, "file_name": doc.file_name, "content_type": doc.content_type,
            "status": doc.status, "rejection_reason": doc.rejection_reason, "verified_at": doc.verified_at,
            "created_at": doc.created_at, "url": file_url(BUCKET, doc.storage_path, 600) if include_url else None,
        }
