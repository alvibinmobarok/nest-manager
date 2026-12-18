import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel

StaffRole = Literal["manager", "maintenance_staff", "gatekeeper"]


class UserOut(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None = None
    role: str
    is_active: bool
    work_property_id: uuid.UUID | None = None
    organization_name: str | None = None
    employee_code: str | None = None
    specialty: str | None = None
    shift: str | None = None
    created_at: datetime


class ContactUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)


class StaffCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    role: StaffRole
    password: str | None = Field(default=None, min_length=8, max_length=72, description="Required with Supabase Auth")
    work_property_id: uuid.UUID | None = None
    employee_code: str | None = Field(default=None, max_length=40)
    specialty: str | None = Field(default=None, max_length=60)
    shift: str | None = Field(default=None, max_length=30)


class UserAdminUpdate(BaseModel):
    is_active: bool | None = None
    phone: str | None = Field(default=None, max_length=30)
    work_property_id: uuid.UUID | None = None
    clear_work_property: bool = False
    employee_code: str | None = Field(default=None, max_length=40)
    specialty: str | None = Field(default=None, max_length=60)
    shift: str | None = Field(default=None, max_length=30)
    organization_name: str | None = Field(default=None, max_length=150)


class DevLogin(BaseModel):
    email: EmailStr


class DevRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=30)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class AppConfig(BaseModel):
    auth_mode: str
    storage_backend: str
    payment_gateway: str
    signaling: str
    realtime: bool
    currency: str
    timezone: str
    environment: str
