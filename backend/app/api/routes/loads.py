from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import DISPATCH_WRITE, get_current_user
from app.core.database import get_db
from app.core.events import manager
from app.models import LoadPriority, LoadStatus
from app.schemas.common import Page
from app.schemas.load import LoadCreate, LoadOut, LoadStatusUpdate, LoadUpdate
from app.services.intelligence import IntelligenceService
from app.services.loads import LoadService

router = APIRouter(prefix="/loads", tags=["Loads"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=Page[LoadOut])
async def list_loads(
    status_: list[LoadStatus] | None = Query(None, alias="status"),
    priority: LoadPriority | None = None,
    driver_id: str | None = None,
    search: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    items, total = await LoadService(db).list(
        {"status": status_, "priority": priority, "assigned_driver_id": driver_id}, search, limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/stats")
async def load_stats(db: AsyncSession = Depends(get_db)):
    return await LoadService(db).stats()


@router.get("/at-risk", summary="Active loads predicted to arrive late")
async def at_risk(db: AsyncSession = Depends(get_db)):
    return await IntelligenceService(db).at_risk_loads()


@router.get("/{load_id}", response_model=LoadOut)
async def get_load(load_id: str, db: AsyncSession = Depends(get_db)):
    return await LoadService(db).get(load_id)


@router.get("/{load_id}/eta", summary="Predict ETA and on-time probability")
async def load_eta(load_id: str, db: AsyncSession = Depends(get_db)):
    return await IntelligenceService(db).predict_eta(load_id)


@router.post("", response_model=LoadOut, status_code=status.HTTP_201_CREATED, dependencies=[Depends(DISPATCH_WRITE)])
async def create_load(payload: LoadCreate, db: AsyncSession = Depends(get_db)):
    load = await LoadService(db).create(payload)
    await manager.broadcast("load_created", {"load_id": load.id, "load_number": load.load_number})
    return load


@router.patch("/{load_id}", response_model=LoadOut, dependencies=[Depends(DISPATCH_WRITE)])
async def update_load(load_id: str, payload: LoadUpdate, db: AsyncSession = Depends(get_db)):
    return await LoadService(db).update(load_id, payload)


@router.post("/{load_id}/status", response_model=LoadOut, dependencies=[Depends(DISPATCH_WRITE)])
async def change_status(load_id: str, payload: LoadStatusUpdate, db: AsyncSession = Depends(get_db)):
    load = await LoadService(db).change_status(load_id, payload.status)
    await manager.broadcast("load_status", {"load_id": load.id, "load_number": load.load_number,
                                            "status": load.status.value})
    return load


@router.delete("/{load_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(DISPATCH_WRITE)])
async def delete_load(load_id: str, db: AsyncSession = Depends(get_db)):
    await LoadService(db).delete(load_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
