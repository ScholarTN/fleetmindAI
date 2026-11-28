from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator

from app.models.truck import FuelType, TruckStatus
from app.schemas.common import ORMModel


class TruckCreate(BaseModel):
    truck_number: str = Field(..., max_length=30)
    vin: str = Field(..., min_length=17, max_length=17)
    license_plate: str = Field(..., max_length=25)
    make: str
    model: str
    year: int = Field(..., ge=1980, le=2100)
    fuel_type: FuelType = FuelType.DIESEL
    mileage: int = Field(0, ge=0)
    fuel_level: float = Field(100.0, ge=0, le=100)
    tank_capacity_gal: float = Field(150.0, gt=0)
    current_location: str | None = None
    service_interval_miles: int = Field(25000, gt=0)
    last_service_date: date | None = None
    next_service_date: date | None = None
    notes: str | None = None

    @field_validator("vin", "truck_number", "license_plate")
    @classmethod
    def upper(cls, v: str) -> str:
        return v.strip().upper()


class TruckUpdate(BaseModel):
    truck_number: str | None = None
    license_plate: str | None = None
    make: str | None = None
    model: str | None = None
    year: int | None = Field(None, ge=1980, le=2100)
    status: TruckStatus | None = None
    fuel_type: FuelType | None = None
    fuel_level: float | None = Field(None, ge=0, le=100)
    mileage: int | None = Field(None, ge=0)
    current_location: str | None = None
    current_lat: float | None = None
    current_lon: float | None = None
    last_service_date: date | None = None
    next_service_date: date | None = None
    service_interval_miles: int | None = Field(None, gt=0)
    notes: str | None = None


class TruckOut(ORMModel):
    id: str
    truck_number: str
    vin: str
    license_plate: str
    make: str
    model: str
    year: int
    fuel_type: FuelType
    status: TruckStatus
    mileage: int
    fuel_level: float
    tank_capacity_gal: float
    current_location: str | None
    current_lat: float | None
    current_lon: float | None
    last_service_date: date | None
    last_service_mileage: int
    service_interval_miles: int
    miles_since_service: int
    next_service_date: date | None
    assigned_driver_id: str | None
    assigned_trailer_id: str | None
    current_load_id: str | None
    notes: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TruckAssignDriver(BaseModel):
    driver_id: str | None  # None to unassign
