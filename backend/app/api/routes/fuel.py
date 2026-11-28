from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import get_current_user
from app.core.database import get_db
from app.schemas.common import Page
from app.schemas.fuel import FuelLogCreate, FuelLogOut
from app.services.fuel import FuelService

router = APIRouter(prefix="/fuel", tags=["Fuel"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=Page[FuelLogOut])
async def list_logs(
    truck_id: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    items, total = await FuelService(db).list({"truck_id": truck_id}, None, limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.post("", response_model=FuelLogOut, status_code=status.HTTP_201_CREATED,
             summary="Log a fuel purchase (drivers and dispatchers)")
async def log_fuel(payload: FuelLogCreate, db: AsyncSession = Depends(get_db)):
    return await FuelService(db).create(payload)


@router.get("/analytics", summary="Fuel consumption analytics and savings insights")
async def fuel_analytics(days: int = Query(90, ge=7, le=365), db: AsyncSession = Depends(get_db)):
    return await FuelService(db).analytics(days)
