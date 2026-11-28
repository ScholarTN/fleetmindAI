from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.models.trailer import TrailerStatus, TrailerType
from app.schemas.common import ORMModel


class TrailerCreate(BaseModel):
    trailer_number: str = Field(..., min_length=1, max_length=30, examples=["TR-2001"])
    trailer_type: TrailerType
    length_ft: int = Field(53, gt=0, le=60)
    capacity_lbs: int = Field(44000, gt=0, le=80000)
    status: TrailerStatus = TrailerStatus.AVAILABLE
    current_location: str | None = Field(None, max_length=200)
    last_inspection_date: date | None = None
    next_inspection_due: date | None = None
    notes: str | None = None

    @field_validator("trailer_number")
    @classmethod
    def upper(cls, v: str) -> str:
        return v.strip().upper()


class TrailerUpdate(BaseModel):
    trailer_type: TrailerType | None = None
    length_ft: int | None = Field(None, gt=0, le=60)
    capacity_lbs: int | None = Field(None, gt=0, le=80000)
    status: TrailerStatus | None = None
    assigned_truck_id: str | None = None
    current_location: str | None = Field(None, max_length=200)
    last_inspection_date: date | None = None
    next_inspection_due: date | None = None
    notes: str | None = None


class TrailerOut(ORMModel):
    id: str
    trailer_number: str
    trailer_type: TrailerType
    length_ft: int
    capacity_lbs: int
    status: TrailerStatus
    assigned_driver_id: str | None
    assigned_truck_id: str | None
    current_location: str | None
    last_inspection_date: date | None
    next_inspection_due: date | None
    notes: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
