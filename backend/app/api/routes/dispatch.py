from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import DISPATCH_WRITE, get_current_user
from app.core.database import get_db
from app.core.events import manager
from app.schemas.dispatch import DispatchAssign
from app.schemas.driver import DriverOut
from app.schemas.load import LoadOut
from app.services.dispatch import DispatchService
from app.services.intelligence import IntelligenceService

router = APIRouter(prefix="/dispatch", tags=["Dispatch"], dependencies=[Depends(get_current_user)])


@router.get("/board")
async def board(db: AsyncSession = Depends(get_db)):
    columns = await DispatchService(db).board()
    return {k: [LoadOut.model_validate(l) for l in v] for k, v in columns.items()}


@router.get("/recommendations/{load_id}", summary="AI dispatch recommendations for a load")
async def recommendations(load_id: str, limit: int = 5, db: AsyncSession = Depends(get_db)):
    return await IntelligenceService(db).recommend_drivers(load_id, limit)


@router.post("/assign", response_model=LoadOut, dependencies=[Depends(DISPATCH_WRITE)])
async def assign(payload: DispatchAssign, db: AsyncSession = Depends(get_db)):
    load = await DispatchService(db).assign(payload.load_id, payload.driver_id, payload.truck_id, payload.trailer_id)
    await manager.broadcast("load_assigned", {"load_id": load.id, "load_number": load.load_number})
    return load


@router.post("/unassign/{load_id}", response_model=LoadOut, dependencies=[Depends(DISPATCH_WRITE)])
async def unassign(load_id: str, db: AsyncSession = Depends(get_db)):
    load = await DispatchService(db).unassign(load_id)
    await manager.broadcast("load_unassigned", {"load_id": load.id, "load_number": load.load_number})
    return load


@router.get("/available-drivers", response_model=list[DriverOut])
async def available_drivers(db: AsyncSession = Depends(get_db)):
    return await DispatchService(db).available_drivers()


@router.get("/unassigned-loads", response_model=list[LoadOut])
async def unassigned_loads(db: AsyncSession = Depends(get_db)):
    return await DispatchService(db).unassigned_loads()
