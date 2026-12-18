"""Controller for feature 1 - Room Search with Map & Real-Time Availability (Sahid)."""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.schemas.search import SearchCriteria, SearchResult
from app.services.room_search_service import RoomSearchService

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("/rooms", response_model=list[SearchResult])
def search_rooms(
    start_date: date,
    end_date: date,
    property_id: uuid.UUID | None = None,
    city: str | None = None,
    room_type: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    amenities: list[str] = Query(default=[]),
    min_beds: int = 1,
    sort: str = "price_asc",
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        criteria = SearchCriteria(
            start_date=start_date, end_date=end_date, property_id=property_id, city=city or None,
            room_type=room_type or None, min_price=min_price, max_price=max_price,
            amenities=[a for item in amenities for a in item.split(",")], min_beds=min_beds, sort=sort,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()[0]["msg"].replace("Value error, ", "")) from exc
    return RoomSearchService(db).search(criteria)


@router.get("/cities")
def cities(_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return RoomSearchService(db).cities()
