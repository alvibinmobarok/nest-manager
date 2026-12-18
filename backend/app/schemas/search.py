import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import Money


class SearchCriteria(BaseModel):
    start_date: date
    end_date: date
    property_id: uuid.UUID | None = None
    city: str | None = None
    room_type: str | None = None
    min_price: float | None = Field(default=None, ge=0)
    max_price: float | None = Field(default=None, ge=0)
    amenities: list[str] = []
    min_beds: int = Field(default=1, ge=1, le=20)
    sort: Literal["price_asc", "price_desc", "most_beds"] = "price_asc"

    @model_validator(mode="after")
    def _dates(self) -> "SearchCriteria":
        if self.end_date <= self.start_date:
            raise ValueError("End date must be after start date.")
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("Minimum price is higher than maximum price.")
        return self


class BedBrief(BaseModel):
    id: uuid.UUID
    bed_number: str


class PropertyPin(BaseModel):
    id: uuid.UUID
    name: str
    address: str
    city: str
    area: str | None = None
    latitude: float | None = None
    longitude: float | None = None


class SearchResult(BaseModel):
    room_id: uuid.UUID
    room_number: str
    room_type: str
    label: str
    monthly_rent: Money
    amenities: list[str]
    capacity: int
    available_count: int
    available_beds: list[BedBrief]
    photo_url: str | None = None
    property: PropertyPin
