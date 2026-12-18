"""Controller for feature 10 - Room Asset & Inventory Tracking (Alvi Bin Mobarok)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ManagerOrOwner, get_current_user
from app.models.user import User
from app.schemas.asset import AssetCreate, AssetOut, AssetSummary, AssetUpdate, QuantityAdjust
from app.services.asset_service import AssetService

router = APIRouter(prefix="/api", tags=["assets"])


@router.get("/assets", response_model=list[AssetOut])
def list_assets(
    room_id: uuid.UUID | None = None, property_id: uuid.UUID | None = None, condition: str | None = None,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    svc = AssetService(db)
    return [svc.to_out(a) for a in svc.list_assets(user, room_id, property_id, condition)]


@router.get("/assets/summary", response_model=AssetSummary)
def summary(property_id: uuid.UUID | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AssetService(db).summary(user, property_id)


@router.post("/rooms/{room_id}/assets", response_model=AssetOut, status_code=201)
def create_asset(room_id: uuid.UUID, data: AssetCreate, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = AssetService(db)
    asset = svc.create(user, room_id, data)
    db.commit()
    return svc.to_out(asset)


@router.patch("/assets/{asset_id}", response_model=AssetOut)
def update_asset(asset_id: uuid.UUID, data: AssetUpdate, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = AssetService(db)
    asset = svc.update(user, asset_id, data)
    db.commit()
    return svc.to_out(asset)


@router.post("/assets/{asset_id}/adjust", response_model=AssetOut)
def adjust_quantity(asset_id: uuid.UUID, data: QuantityAdjust, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = AssetService(db)
    asset = svc.adjust(user, asset_id, data.delta)
    db.commit()
    return svc.to_out(asset)


@router.delete("/assets/{asset_id}", status_code=204)
def delete_asset(asset_id: uuid.UUID, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    AssetService(db).delete(user, asset_id)
    db.commit()
