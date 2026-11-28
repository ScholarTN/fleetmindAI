from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import DRIVER_WRITE, get_current_user
from app.core.database import get_db
from app.models import DriverAvailability, DriverStatus
from app.schemas.common import Page
from app.schemas.driver import DriverCreate, DriverOut, DriverUpdate, HOSUpdate
from app.services.drivers import DriverService
from app.services.intelligence import IntelligenceService

router = APIRouter(prefix="/drivers", tags=["Drivers"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=Page[DriverOut])
async def list_drivers(
    status_: DriverStatus | None = Query(None, alias="status"),
    availability: DriverAvailability | None = None,
    search: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    items, total = await DriverService(db).list(
        {"status": status_, "availability": availability}, search, limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/stats")
async def driver_stats(db: AsyncSession = Depends(get_db)):
    return await DriverService(db).stats()


@router.get("/performance", summary="Driver performance insights (leaderboard)")
async def driver_performance(db: AsyncSession = Depends(get_db)):
    return await IntelligenceService(db).driver_leaderboard()


@router.get("/{driver_id}", response_model=DriverOut)
async def get_driver(driver_id: str, db: AsyncSession = Depends(get_db)):
    return await DriverService(db).get(driver_id)


@router.get("/{driver_id}/insights")
async def driver_insights(driver_id: str, db: AsyncSession = Depends(get_db)):
    return IntelligenceService.driver_insight(await DriverService(db).get(driver_id))


@router.post("", response_model=DriverOut, status_code=status.HTTP_201_CREATED, dependencies=[Depends(DRIVER_WRITE)])
async def create_driver(payload: DriverCreate, db: AsyncSession = Depends(get_db)):
    return await DriverService(db).create(payload)


@router.patch("/{driver_id}", response_model=DriverOut, dependencies=[Depends(DRIVER_WRITE)])
async def update_driver(driver_id: str, payload: DriverUpdate, db: AsyncSession = Depends(get_db)):
    return await DriverService(db).update(driver_id, payload)


@router.post("/{driver_id}/hos", response_model=DriverOut, summary="Log duty time against HOS clocks")
async def log_hos(driver_id: str, payload: HOSUpdate, db: AsyncSession = Depends(get_db)):
    return await DriverService(db).log_hos(driver_id, payload)


@router.delete("/{driver_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(DRIVER_WRITE)])
async def delete_driver(driver_id: str, db: AsyncSession = Depends(get_db)):
    await DriverService(db).delete(driver_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
