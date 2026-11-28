from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.copilot import FleetCopilot
from app.api.dependencies.auth import SAFETY_WRITE, get_current_user
from app.core.database import get_db
from app.core.events import manager
from app.models import IncidentSeverity, IncidentType
from app.schemas.common import Page
from app.schemas.incident import IncidentCreate, IncidentOut, IncidentResolve, IncidentUpdate
from app.services.incidents import IncidentService

router = APIRouter(prefix="/incidents", tags=["Incidents"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=Page[IncidentOut])
async def list_incidents(
    is_resolved: bool | None = None,
    severity: IncidentSeverity | None = None,
    incident_type: IncidentType | None = None,
    driver_id: str | None = None,
    load_id: str | None = None,
    truck_id: str | None = None,
    search: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    filters = {"is_resolved": is_resolved, "severity": severity, "incident_type": incident_type,
               "driver_id": driver_id, "load_id": load_id, "truck_id": truck_id}
    items, total = await IncidentService(db).list(filters, search, limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/stats")
async def incident_stats(db: AsyncSession = Depends(get_db)):
    return await IncidentService(db).stats()


@router.get("/{incident_id}", response_model=IncidentOut)
async def get_incident(incident_id: str, db: AsyncSession = Depends(get_db)):
    return await IncidentService(db).get(incident_id)


@router.post("", response_model=IncidentOut, status_code=status.HTTP_201_CREATED,
             summary="Report an incident (any signed-in user); an AI response playbook is attached")
async def create_incident(payload: IncidentCreate, db: AsyncSession = Depends(get_db)):
    incident = await IncidentService(db).create(payload)
    await manager.broadcast("incident_created", {"id": incident.id, "title": incident.title,
                                                 "severity": incident.severity.value})
    return incident


@router.patch("/{incident_id}", response_model=IncidentOut, dependencies=[Depends(SAFETY_WRITE)])
async def update_incident(incident_id: str, payload: IncidentUpdate, db: AsyncSession = Depends(get_db)):
    return await IncidentService(db).update(incident_id, payload)


@router.post("/{incident_id}/resolve", response_model=IncidentOut, dependencies=[Depends(SAFETY_WRITE)])
async def resolve_incident(incident_id: str, payload: IncidentResolve, db: AsyncSession = Depends(get_db)):
    return await IncidentService(db).resolve(incident_id, payload.resolution_notes)


@router.post("/{incident_id}/ai-analysis", summary="Ask the copilot for a tailored response plan")
async def ai_analysis(incident_id: str, db: AsyncSession = Depends(get_db)):
    incident = await IncidentService(db).get(incident_id)
    copilot = FleetCopilot(db)
    if copilot.provider is None:
        return {"analysis": incident.ai_recommended_action, "provider": "offline"}
    prompt = (f"Incident {incident.incident_number} ({incident.incident_type.value}, {incident.severity.value}): "
              f"{incident.title}. {incident.description} Location: {incident.location or 'unknown'}. "
              "Give a concise, step-by-step response plan citing company policy, and state the impact on any load.")
    reply = await copilot.chat(prompt)
    return {"analysis": reply.answer, "provider": reply.provider, "tools_used": reply.tools_used}
