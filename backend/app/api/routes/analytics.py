from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import get_current_user
from app.core import geo
from app.core.database import get_db
from app.services.analytics import AnalyticsService
from app.services.intelligence import IntelligenceService

router = APIRouter(tags=["Analytics & Planning"], dependencies=[Depends(get_current_user)])


class RouteRequest(BaseModel):
    start: str = Field(..., examples=["Chicago, IL"])
    stops: list[str] = Field(..., min_length=1, max_length=12, examples=[["Dallas, TX", "Memphis, TN", "Atlanta, GA"]])
    return_to_start: bool = False
    mpg: float = Field(6.8, gt=1, lt=30)


@router.get("/analytics/dashboard", summary="Fleet dashboard KPIs, trends and alerts (cached)")
async def dashboard(db: AsyncSession = Depends(get_db)):
    return await AnalyticsService(db).dashboard()


@router.get("/analytics/live", summary="Current truck positions for the live map")
async def live(db: AsyncSession = Depends(get_db)):
    return await AnalyticsService(db).live_positions()


@router.post("/routes/optimize", summary="Optimise a multi-stop route (nearest-neighbour + 2-opt)")
async def optimize(payload: RouteRequest):
    return IntelligenceService.optimize_route(payload.start, payload.stops, payload.return_to_start, payload.mpg)


@router.get("/routes/locations", summary="Supported freight hubs for routing")
async def locations():
    return [{"name": k, "lat": v[0], "lon": v[1]} for k, v in sorted(geo.CITY_COORDS.items())]
