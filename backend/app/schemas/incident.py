from datetime import datetime

from pydantic import BaseModel, Field

from app.models.incident import IncidentSeverity, IncidentType
from app.schemas.common import ORMModel


class IncidentCreate(BaseModel):
    incident_type: IncidentType
    severity: IncidentSeverity = IncidentSeverity.MEDIUM
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    location: str | None = None
    driver_id: str | None = None
    load_id: str | None = None
    truck_id: str | None = None
    occurred_at: datetime | None = None


class IncidentUpdate(BaseModel):
    severity: IncidentSeverity | None = None
    title: str | None = None
    description: str | None = None
    location: str | None = None
    ai_recommended_action: str | None = None


class IncidentResolve(BaseModel):
    resolution_notes: str = Field(..., min_length=1)


class IncidentOut(ORMModel):
    id: str
    incident_number: str
    incident_type: IncidentType
    severity: IncidentSeverity
    title: str
    description: str
    location: str | None
    driver_id: str | None
    load_id: str | None
    truck_id: str | None
    ai_recommended_action: str | None
    is_resolved: bool
    resolved_at: datetime | None
    resolution_notes: str | None
    occurred_at: datetime
    created_at: datetime
