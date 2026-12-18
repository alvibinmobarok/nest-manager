"""Controller for feature 4 - Property & Room Management (Sahid Hasan Mitul)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ManagerOrOwner, OwnerOnly, get_current_user
from app.models.user import User
from app.schemas.property import (
    AMENITIES, BedCreate, BedOut, BedUpdate, BuildingCreate, BuildingOut, FloorCreate, FloorOut, ManagerAssign,
    PhotoAdd, PropertyCreate, PropertyOut, PropertySummary, PropertyTree, PropertyUpdate, RoomCreate, RoomDetail,
    RoomOut, RoomUpdate,
)
from app.services.property_service import PropertyService

router = APIRouter(prefix="/api", tags=["properties"])


@router.get("/amenities")
def amenities():
    return AMENITIES


@router.get("/properties", response_model=list[PropertySummary])
def list_properties(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc = PropertyService(db)
    out = []
    for prop in svc.list_for(user):
        item = PropertySummary.model_validate(prop).model_dump()
        if user.role != "tenant":
            item.update(svc.summary(prop))
        out.append(item)
    return out


@router.post("/properties", response_model=PropertyOut, status_code=201)
def create_property(data: PropertyCreate, owner: User = OwnerOnly, db: Session = Depends(get_db)):
    prop = PropertyService(db).create(owner, data)
    db.commit()
    return prop


@router.get("/properties/{property_id}", response_model=PropertyTree)
def property_tree(property_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return PropertyService(db).tree(user, property_id)


@router.patch("/properties/{property_id}", response_model=PropertyOut)
def update_property(property_id: uuid.UUID, data: PropertyUpdate, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    prop = PropertyService(db).update(user, property_id, data)
    db.commit()
    return prop


@router.delete("/properties/{property_id}", status_code=204)
def delete_property(property_id: uuid.UUID, owner: User = OwnerOnly, db: Session = Depends(get_db)):
    PropertyService(db).delete(owner, property_id)
    db.commit()


@router.put("/properties/{property_id}/manager", response_model=PropertyOut)
def assign_manager(property_id: uuid.UUID, data: ManagerAssign, owner: User = OwnerOnly, db: Session = Depends(get_db)):
    prop = PropertyService(db).assign_manager(owner, property_id, data.manager_id)
    db.commit()
    return prop


@router.post("/properties/{property_id}/buildings", response_model=BuildingOut, status_code=201)
def add_building(property_id: uuid.UUID, data: BuildingCreate, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    building = PropertyService(db).add_building(user, property_id, data)
    db.commit()
    return BuildingOut(id=building.id, name=building.name, floors=[])


@router.patch("/buildings/{building_id}", response_model=BuildingOut)
def rename_building(building_id: uuid.UUID, data: BuildingCreate, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    building = PropertyService(db).rename_building(user, building_id, data)
    db.commit()
    return BuildingOut(id=building.id, name=building.name, floors=[])


@router.delete("/buildings/{building_id}", status_code=204)
def delete_building(building_id: uuid.UUID, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    PropertyService(db).delete_building(user, building_id)
    db.commit()


@router.post("/buildings/{building_id}/floors", response_model=FloorOut, status_code=201)
def add_floor(building_id: uuid.UUID, data: FloorCreate, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    floor = PropertyService(db).add_floor(user, building_id, data)
    db.commit()
    return FloorOut(id=floor.id, floor_number=floor.floor_number, rooms=[])


@router.delete("/floors/{floor_id}", status_code=204)
def delete_floor(floor_id: uuid.UUID, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    PropertyService(db).delete_floor(user, floor_id)
    db.commit()


@router.post("/floors/{floor_id}/rooms", response_model=RoomOut, status_code=201)
def add_room(floor_id: uuid.UUID, data: RoomCreate, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = PropertyService(db)
    room = svc.add_room(user, floor_id, data)
    db.commit()
    return svc.room_dict(room, show_names=True)


@router.get("/rooms/{room_id}", response_model=RoomDetail)
def room_detail(room_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return PropertyService(db).room_detail(user, room_id)


@router.patch("/rooms/{room_id}", response_model=RoomOut)
def update_room(room_id: uuid.UUID, data: RoomUpdate, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = PropertyService(db)
    room = svc.update_room(user, room_id, data)
    db.commit()
    return svc.room_dict(room, show_names=True)


@router.delete("/rooms/{room_id}", status_code=204)
def delete_room(room_id: uuid.UUID, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    PropertyService(db).delete_room(user, room_id)
    db.commit()


@router.post("/rooms/{room_id}/photos", response_model=RoomOut)
def add_photo(room_id: uuid.UUID, data: PhotoAdd, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = PropertyService(db)
    room = svc.add_photo(user, room_id, data.path)
    db.commit()
    return svc.room_dict(room, show_names=True)


@router.delete("/rooms/{room_id}/photos", response_model=RoomOut)
def remove_photo(room_id: uuid.UUID, path: str, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    svc = PropertyService(db)
    room = svc.remove_photo(user, room_id, path)
    db.commit()
    return svc.room_dict(room, show_names=True)


@router.post("/rooms/{room_id}/beds", response_model=BedOut, status_code=201)
def add_bed(room_id: uuid.UUID, data: BedCreate, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    bed = PropertyService(db).add_bed(user, room_id, data.bed_number)
    db.commit()
    return BedOut(id=bed.id, bed_number=bed.bed_number, status=bed.status)


@router.patch("/beds/{bed_id}", response_model=BedOut)
def update_bed(bed_id: uuid.UUID, data: BedUpdate, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    bed = PropertyService(db).set_bed_status(user, bed_id, data.status)
    db.commit()
    return BedOut(id=bed.id, bed_number=bed.bed_number, status=bed.status, occupancy="maintenance" if bed.status == "maintenance" else "available")


@router.delete("/beds/{bed_id}", status_code=204)
def delete_bed(bed_id: uuid.UUID, user: User = ManagerOrOwner, db: Session = Depends(get_db)):
    PropertyService(db).delete_bed(user, bed_id)
    db.commit()
