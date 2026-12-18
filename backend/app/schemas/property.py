import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel, PositiveMoney, UserBrief, Money

PropertyType = Literal["hostel", "apartment", "mixed"]
RoomType = Literal["single", "double", "triple", "dormitory", "studio", "apartment"]
RoomStatus = Literal["active", "maintenance", "inactive"]
BedStatus = Literal["available", "maintenance"]

AMENITIES = [
    "wifi", "ac", "attached_bath", "balcony", "hot_water", "study_table", "wardrobe",
    "laundry", "kitchen", "generator", "lift", "cctv", "parking", "meals",
]


class PropertyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    property_type: PropertyType = "hostel"
    address: str = Field(min_length=3, max_length=255)
    city: str = Field(default="Dhaka", max_length=80)
    area: str | None = Field(default=None, max_length=80)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    description: str | None = None
    house_rules: str | None = None


class PropertyUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    property_type: PropertyType | None = None
    address: str | None = Field(default=None, min_length=3, max_length=255)
    city: str | None = Field(default=None, max_length=80)
    area: str | None = Field(default=None, max_length=80)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    description: str | None = None
    house_rules: str | None = None
    is_active: bool | None = None


class ManagerAssign(BaseModel):
    manager_id: uuid.UUID | None


class PropertyOut(ORMModel):
    id: uuid.UUID
    name: str
    property_type: str
    address: str
    city: str
    area: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    description: str | None = None
    house_rules: str | None = None
    is_active: bool
    manager_id: uuid.UUID | None = None
    manager: UserBrief | None = None


class PropertySummary(PropertyOut):
    total_beds: int = 0
    occupied_beds: int = 0
    reserved_beds: int = 0
    available_beds: int = 0
    maintenance_beds: int = 0
    occupancy_rate: float = 0.0


class BuildingCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class FloorCreate(BaseModel):
    floor_number: int = Field(ge=-5, le=200)


class RoomCreate(BaseModel):
    room_number: str = Field(min_length=1, max_length=20)
    room_type: RoomType = "double"
    capacity: int = Field(default=2, ge=1, le=20)
    monthly_rent: PositiveMoney
    amenities: list[str] = []
    description: str | None = None


class RoomUpdate(BaseModel):
    room_number: str | None = Field(default=None, min_length=1, max_length=20)
    room_type: RoomType | None = None
    monthly_rent: PositiveMoney | None = None
    amenities: list[str] | None = None
    description: str | None = None
    status: RoomStatus | None = None


class PhotoAdd(BaseModel):
    path: str


class BedCreate(BaseModel):
    bed_number: str | None = Field(default=None, max_length=10)


class BedUpdate(BaseModel):
    status: BedStatus


class BedOut(ORMModel):
    id: uuid.UUID
    bed_number: str
    status: str
    occupancy: str = "available"  # available | reserved | occupied | maintenance
    occupant_name: str | None = None
    occupied_until: str | None = None


class RoomOut(ORMModel):
    id: uuid.UUID
    room_number: str
    room_type: str
    capacity: int
    monthly_rent: Money
    amenities: list[str]
    description: str | None = None
    status: str
    label: str
    property_id: uuid.UUID
    building_id: uuid.UUID
    floor_id: uuid.UUID
    photo_urls: list[str] = []
    photo_paths: list[str] = []  # same order as photo_urls; used to remove a photo
    beds: list[BedOut] = []


class FloorOut(ORMModel):
    id: uuid.UUID
    floor_number: int
    rooms: list[RoomOut] = []


class BuildingOut(ORMModel):
    id: uuid.UUID
    name: str
    floors: list[FloorOut] = []


class PropertyTree(PropertySummary):
    buildings: list[BuildingOut] = []


class RoomDetail(RoomOut):
    property: PropertyOut
    floor_number: int
    building_name: str
