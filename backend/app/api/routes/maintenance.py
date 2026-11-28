from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import FLEET_WRITE, get_current_user
from app.core.database import get_db
from app.models import MaintenanceStatus, MaintenanceType
from app.schemas.common import Page
from app.schemas.maintenance import MaintenanceComplete, MaintenanceCreate, MaintenanceOut, MaintenanceUpdate
from app.services.maintenance import MaintenanceService

router = APIRouter(prefix="/maintenance", tags=["Maintenance"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=Page[MaintenanceOut])
async def list_records(
    truck_id: str | None = None,
    status_: MaintenanceStatus | None = Query(None, alias="status"),
    maintenance_type: MaintenanceType | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    items, total = await MaintenanceService(db).list(
        {"truck_id": truck_id, "status": status_, "maintenance_type": maintenance_type}, None, limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.post("", response_model=MaintenanceOut, status_code=status.HTTP_201_CREATED, dependencies=[Depends(FLEET_WRITE)])
async def schedule(payload: MaintenanceCreate, db: AsyncSession = Depends(get_db)):
    return await MaintenanceService(db).create(payload)


@router.patch("/{record_id}", response_model=MaintenanceOut, dependencies=[Depends(FLEET_WRITE)])
async def update_record(record_id: str, payload: MaintenanceUpdate, db: AsyncSession = Depends(get_db)):
    return await MaintenanceService(db).update(record_id, payload)


@router.post("/{record_id}/start", response_model=MaintenanceOut, dependencies=[Depends(FLEET_WRITE)])
async def start(record_id: str, db: AsyncSession = Depends(get_db)):
    return await MaintenanceService(db).start(record_id)


@router.post("/{record_id}/complete", response_model=MaintenanceOut, dependencies=[Depends(FLEET_WRITE)])
async def complete(record_id: str, payload: MaintenanceComplete, db: AsyncSession = Depends(get_db)):
    return await MaintenanceService(db).complete(record_id, payload.cost_usd, payload.odometer, payload.notes)


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(FLEET_WRITE)])
async def delete_record(record_id: str, db: AsyncSession = Depends(get_db)):
    await MaintenanceService(db).delete(record_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
