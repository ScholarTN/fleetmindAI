from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class FuelLogCreate(BaseModel):
    truck_id: str
    driver_id: str | None = None
    gallons: float = Field(..., gt=0, le=400)
    price_per_gallon: float = Field(..., gt=0, le=20)
    odometer: int = Field(..., ge=0)
    location: str | None = None
    fueled_at: datetime | None = None


class FuelLogOut(ORMModel):
    id: str
    truck_id: str
    driver_id: str | None
    gallons: float
    price_per_gallon: float
    total_cost: float
    odometer: int
    location: str | None
    fueled_at: datetime
