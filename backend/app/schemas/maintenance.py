from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.maintenance import MaintenanceStatus, MaintenanceType
from app.schemas.common import ORMModel


class MaintenanceCreate(BaseModel):
    truck_id: str
    maintenance_type: MaintenanceType
    description: str = Field(..., min_length=1)
    scheduled_date: date
    cost_usd: float = Field(0.0, ge=0)
    vendor: str | None = None
    notes: str | None = None


class MaintenanceUpdate(BaseModel):
    maintenance_type: MaintenanceType | None = None
    status: MaintenanceStatus | None = None
    description: str | None = None
    scheduled_date: date | None = None
    cost_usd: float | None = Field(None, ge=0)
    vendor: str | None = None
    notes: str | None = None


class MaintenanceComplete(BaseModel):
    cost_usd: float | None = Field(None, ge=0)
    odometer: int | None = Field(None, ge=0)
    notes: str | None = None


class MaintenanceOut(ORMModel):
    id: str
    truck_id: str
    maintenance_type: MaintenanceType
    status: MaintenanceStatus
    description: str
    scheduled_date: date
    completed_date: date | None
    odometer: int | None
    cost_usd: float
    vendor: str | None
    notes: str | None
    created_at: datetime
