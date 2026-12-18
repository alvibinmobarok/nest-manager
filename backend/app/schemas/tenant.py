import re
import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import Money, ORMModel

BD_PHONE = re.compile(r"^(?:\+?88)?01[3-9]\d{8}$")

DocumentType = Literal["nid", "student_id", "passport", "birth_certificate", "photo", "income_proof", "other"]


def _phone(value: str | None) -> str | None:
    if value is None or value.strip() == "":
        return None
    v = value.replace(" ", "").replace("-", "")
    if not BD_PHONE.match(v):
        raise ValueError("Enter a Bangladeshi mobile number, e.g. 01712345678.")
    return v


class TenantProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = None
    guardian_name: str | None = Field(default=None, max_length=120)
    guardian_contact: str | None = None
    emergency_contact: str | None = None
    nid_number: str | None = None
    date_of_birth: date | None = None
    occupation: str | None = Field(default=None, max_length=100)
    institution: str | None = Field(default=None, max_length=150)
    permanent_address: str | None = Field(default=None, max_length=500)

    @field_validator("phone", "guardian_contact", "emergency_contact")
    @classmethod
    def _phones(cls, value: str | None) -> str | None:
        return _phone(value)

    @field_validator("nid_number")
    @classmethod
    def _nid(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        v = value.strip()
        if not v.isdigit() or len(v) not in (10, 13, 17):
            raise ValueError("NID number must have 10, 13 or 17 digits.")
        return v

    @field_validator("date_of_birth")
    @classmethod
    def _dob(cls, value: date | None) -> date | None:
        if value is not None and (value.year < 1930 or value > date.today()):
            raise ValueError("Enter a valid date of birth.")
        return value


class DocumentCreate(BaseModel):
    document_type: DocumentType
    path: str
    file_name: str = Field(min_length=1, max_length=150)
    content_type: str | None = None


class DocumentOut(ORMModel):
    id: uuid.UUID
    document_type: str
    file_name: str
    content_type: str | None = None
    status: str
    rejection_reason: str | None = None
    verified_at: datetime | None = None
    created_at: datetime
    url: str | None = None


class StayOut(BaseModel):
    allocation_id: uuid.UUID
    bed_label: str
    property_name: str
    start_date: date
    end_date: date
    status: str
    monthly_rent: Money


class TenantProfileOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None = None
    guardian_name: str | None = None
    guardian_contact: str | None = None
    emergency_contact: str | None = None
    nid_number: str | None = None
    date_of_birth: date | None = None
    occupation: str | None = None
    institution: str | None = None
    permanent_address: str | None = None
    is_active: bool
    completeness: int
    missing: list[str]
    verified: bool
    documents: list[DocumentOut] = []
    stays: list[StayOut] = []


class TenantListItem(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    phone: str | None = None
    completeness: int
    verified: bool
    pending_documents: int
    current_stay: str | None = None
