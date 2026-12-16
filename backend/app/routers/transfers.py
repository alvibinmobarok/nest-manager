"""Controller for feature 5 - Room Transfer Requests (Sahid Hasan Mitul)."""

import uuid
from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ManagerOrOwner, TenantOnly, get_current_user
from app.models.user import User
from app.schemas.common import Reason
from app.schemas.transfer import MyStay, TransferCreate, TransferOption, TransferOut
from app.services.transfer_service import TransferService

router = APIRouter(prefix="/api/transfers", tags=["transfers"])


@router.get("", response_model=list[TransferOut])
def history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc = TransferService(db)
    return [svc.to_out(t) for t in svc.history(user)]


@router.get("/my-stay", response_model=MyStay | None)
def my_stay(tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = TransferService(db)
    stay = svc.my_stay(tenant)
    return svc.stay_out(stay) if stay else None


@router.get("/options", response_model=list[TransferOption])
def options(effective_date: date, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    return TransferService(db).options(tenant, effective_date)


@router.post("", response_model=TransferOut, status_code=201)
def request_transfer(data: TransferCreate, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = TransferService(db)
    t = svc.request(tenant, data)
    db.commit()
    return svc.to_out(t)


@router.post("/{transfer_id}/approve", response_model=TransferOut)
def approve(transfer_id: uuid.UUID, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = TransferService(db)
    t = svc.approve(manager, transfer_id)
    db.commit()
    return svc.to_out(t)


@router.post("/{transfer_id}/reject", response_model=TransferOut)
def reject(transfer_id: uuid.UUID, data: Reason, manager: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = TransferService(db)
    t = svc.reject(manager, transfer_id, data.reason)
    db.commit()
    return svc.to_out(t)


@router.post("/{transfer_id}/cancel", response_model=TransferOut)
def cancel(transfer_id: uuid.UUID, tenant: User = TenantOnly, db: Session = Depends(get_db)):
    svc = TransferService(db)
    t = svc.cancel(tenant, transfer_id)
    db.commit()
    return svc.to_out(t)
