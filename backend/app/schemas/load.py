from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.load import LoadPriority, LoadStatus
from app.models.trailer import TrailerType
from app.schemas.common import ORMModel


class LoadCreate(BaseModel):
    load_number: str | None = Field(None, max_length=30, description="Auto-generated when omitted")
    origin_city: str
    origin_state: str = Field(..., min_length=2, max_length=2)
    origin_address: str | None = None
    dest_city: str
    dest_state: str = Field(..., min_length=2, max_length=2)
    dest_address: str | None = None
    estimated_miles: int | None = Field(None, ge=0, description="Calculated from the route when omitted")
    pickup_appointment: datetime
    delivery_appointment: datetime
    commodity: str
    weight_lbs: int = Field(0, ge=0, le=80000)
    trailer_type_required: TrailerType = TrailerType.DRY_VAN
    priority: LoadPriority = LoadPriority.NORMAL
    customer_name: str
    customer_reference: str | None = None
    rate_usd: float = Field(0.0, ge=0)
    notes: str | None = None

    @field_validator("origin_state", "dest_state")
    @classmethod
    def upper(cls, v: str) -> str:
        return v.upper()

    @model_validator(mode="after")
    def check_window(self):
        if self.delivery_appointment <= self.pickup_appointment:
            raise ValueError("delivery_appointment must be after pickup_appointment")
        return self


class LoadUpdate(BaseModel):
    origin_address: str | None = None
    dest_address: str | None = None
    estimated_miles: int | None = Field(None, ge=0)
    pickup_appointment: datetime | None = None
    delivery_appointment: datetime | None = None
    commodity: str | None = None
    weight_lbs: int | None = Field(None, ge=0, le=80000)
    trailer_type_required: TrailerType | None = None
    priority: LoadPriority | None = None
    customer_name: str | None = None
    customer_reference: str | None = None
    rate_usd: float | None = Field(None, ge=0)
    notes: str | None = None


class LoadStatusUpdate(BaseModel):
    status: LoadStatus


class LoadOut(ORMModel):
    id: str
    load_number: str
    origin_city: str
    origin_state: str
    origin_address: str | None
    dest_city: str
    dest_state: str
    dest_address: str | None
    estimated_miles: int
    pickup_appointment: datetime
    delivery_appointment: datetime
    pickup_actual: datetime | None
    delivery_actual: datetime | None
    commodity: str
    weight_lbs: int
    trailer_type_required: TrailerType
    status: LoadStatus
    priority: LoadPriority
    assigned_driver_id: str | None
    assigned_truck_id: str | None
    assigned_trailer_id: str | None
    customer_name: str
    customer_reference: str | None
    rate_usd: float
    rate_per_mile: float
    progress_pct: float
    predicted_eta: datetime | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
