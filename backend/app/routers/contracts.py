"""Controller for feature 7 - Tenancy Contracts & Renewal Management (Alvi Bin Mobarok)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ManagerOrOwner, TenantOnly, get_current_user
from app.models.user import User
from app.schemas.common import Reason
from app.schemas.contract import (
    ContractAccept, ContractCreate, ContractOut, PendingAllocation, RenewalCreate, RenewalDecision, RenewalOut,
)
from app.services.contract_service import ContractService

router = APIRouter(prefix="/api/contracts", tags=["contracts"])


@router.get("", response_model=list[ContractOut])
def list_contracts(status: str | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc = ContractService(db)
    return [svc.to_out(c, include_url=False) for c in svc.list_for(user, status)]


@router.get("/pending-allocations", response_model=list[PendingAllocation])
def pending_allocations(manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    return ContractService(db).pending_allocations(manager)


@router.post("", response_model=ContractOut, status_code=201)
def create_contract(data: ContractCreate, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = ContractService(db)
    contract = svc.create(manager, data)
    db.commit()
    return svc.to_out(contract)


@router.get("/{contract_id}", response_model=ContractOut)
def get_contract(contract_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc = ContractService(db)
    return svc.to_out(svc.get_for(user, contract_id))


@router.get("/{contract_id}/pdf")
def contract_pdf(contract_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"url": ContractService(db).pdf_url(user, contract_id)}


@router.post("/{contract_id}/accept", response_model=ContractOut)
def accept(contract_id: uuid.UUID, data: ContractAccept, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = ContractService(db)
    contract = svc.accept(tenant, contract_id, data.full_name)
    db.commit()
    return svc.to_out(contract)


@router.post("/{contract_id}/decline", response_model=ContractOut)
def decline(contract_id: uuid.UUID, data: Reason, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = ContractService(db)
    contract = svc.decline(tenant, contract_id, data.reason)
    db.commit()
    return svc.to_out(contract)


@router.post("/{contract_id}/renewals", response_model=RenewalOut, status_code=201)
def request_renewal(contract_id: uuid.UUID, data: RenewalCreate, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    renewal = ContractService(db).request_renewal(tenant, contract_id, data)
    db.commit()
    return renewal


@router.post("/renewals/{renewal_id}/decision", response_model=RenewalOut)
def decide_renewal(renewal_id: uuid.UUID, data: RenewalDecision, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    renewal = ContractService(db).decide_renewal(manager, renewal_id, data)
    db.commit()
    return renewal
