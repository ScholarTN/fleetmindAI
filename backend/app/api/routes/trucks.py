from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import FLEET_WRITE, get_current_user
from app.core.database import get_db
from app.models import Incident, IncidentType, TruckStatus
from app.schemas.common import Page
from app.schemas.truck import TruckAssignDriver, TruckCreate, TruckOut, TruckUpdate
from app.services.fleet import TruckService
from app.services.intelligence import IntelligenceService

router = APIRouter(prefix="/trucks", tags=["Trucks"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=Page[TruckOut])
async def list_trucks(
    status_: TruckStatus | None = Query(None, alias="status"),
    search: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    items, total = await TruckService(db).list({"status": status_}, search, limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/stats")
async def truck_stats(db: AsyncSession = Depends(get_db)):
    return await TruckService(db).stats()


@router.get("/maintenance-forecast", summary="Predictive maintenance risk for the whole fleet")
async def maintenance_forecast(db: AsyncSession = Depends(get_db)):
    return await IntelligenceService(db).fleet_maintenance_forecast()


@router.get("/{truck_id}", response_model=TruckOut)
async def get_truck(truck_id: str, db: AsyncSession = Depends(get_db)):
    return await TruckService(db).get(truck_id)


@router.get("/{truck_id}/maintenance-risk")
async def truck_risk(truck_id: str, db: AsyncSession = Depends(get_db)):
    truck = await TruckService(db).get(truck_id)
    breakdowns = await db.scalar(select(func.count(Incident.id)).where(
        Incident.truck_id == truck_id,
        Incident.incident_type.in_([IncidentType.BREAKDOWN, IncidentType.FLAT_TIRE])))
    return await IntelligenceService(db).maintenance_risk(truck, breakdowns or 0)


@router.post("", response_model=TruckOut, status_code=status.HTTP_201_CREATED, dependencies=[Depends(FLEET_WRITE)])
async def create_truck(payload: TruckCreate, db: AsyncSession = Depends(get_db)):
    return await TruckService(db).create(payload)


@router.patch("/{truck_id}", response_model=TruckOut, dependencies=[Depends(FLEET_WRITE)])
async def update_truck(truck_id: str, payload: TruckUpdate, db: AsyncSession = Depends(get_db)):
    return await TruckService(db).update(truck_id, payload)


@router.post("/{truck_id}/assign-driver", response_model=TruckOut, dependencies=[Depends(FLEET_WRITE)])
async def assign_driver(truck_id: str, payload: TruckAssignDriver, db: AsyncSession = Depends(get_db)):
    return await TruckService(db).assign_driver(truck_id, payload.driver_id)


@router.delete("/{truck_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(FLEET_WRITE)])
async def delete_truck(truck_id: str, db: AsyncSession = Depends(get_db)):
    await TruckService(db).delete(truck_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
