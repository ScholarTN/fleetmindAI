from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field

from app.models.driver import DriverAvailability, DriverStatus
from app.schemas.common import ORMModel


class DriverCreate(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(..., max_length=20)
    cdl_number: str = Field(..., max_length=50)
    cdl_expiry: date
    date_of_hire: date
    home_base: str
    current_location: str | None = None
    notes: str | None = None


class DriverUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    cdl_number: str | None = None
    cdl_expiry: date | None = None
    home_base: str | None = None
    current_location: str | None = None
    status: DriverStatus | None = None
    availability: DriverAvailability | None = None
    hos_drive_remaining: float | None = Field(None, ge=0, le=11)
    hos_duty_remaining: float | None = Field(None, ge=0, le=14)
    hos_cycle_remaining: float | None = Field(None, ge=0, le=70)
    safety_score: float | None = Field(None, ge=0, le=100)
    notes: str | None = None


class DriverOut(ORMModel):
    id: str
    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: str
    cdl_number: str
    cdl_expiry: date
    date_of_hire: date
    home_base: str
    current_location: str | None
    current_lat: float | None
    current_lon: float | None
    status: DriverStatus
    availability: DriverAvailability
    hos_drive_remaining: float
    hos_duty_remaining: float
    hos_cycle_remaining: float
    hos_violations: int
    on_time_delivery_rate: float
    total_miles_ytd: int
    safety_score: float
    detention_hours_mtd: float
    loads_completed: int
    assigned_truck_id: str | None
    assigned_trailer_id: str | None
    current_load_id: str | None
    notes: str | None
    is_active: bool
    created_at: datetime


class HOSUpdate(BaseModel):
    """Log duty time. Hours are subtracted from the relevant HOS clocks."""
    driving_hours: float = Field(0, ge=0, le=11)
    on_duty_hours: float = Field(0, ge=0, le=14)
    reset: bool = False  # apply a 10-hour off-duty reset (daily clocks)
    cycle_restart: bool = False  # apply a 34-hour restart (weekly cycle)
