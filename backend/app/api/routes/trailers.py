from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies.auth import FLEET_WRITE, get_current_user
from app.core.database import get_db
from app.models import TrailerStatus, TrailerType
from app.schemas.common import Page
from app.schemas.trailer import TrailerCreate, TrailerOut, TrailerUpdate
from app.services.fleet import TrailerService

router = APIRouter(prefix="/trailers", tags=["Trailers"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=Page[TrailerOut])
async def list_trailers(
    status_: TrailerStatus | None = Query(None, alias="status"),
    trailer_type: TrailerType | None = None,
    search: str | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    items, total = await TrailerService(db).list(
        {"status": status_, "trailer_type": trailer_type}, search, limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.get("/stats")
async def trailer_stats(db: AsyncSession = Depends(get_db)):
    return await TrailerService(db).stats()


@router.get("/{trailer_id}", response_model=TrailerOut)
async def get_trailer(trailer_id: str, db: AsyncSession = Depends(get_db)):
    return await TrailerService(db).get(trailer_id)


@router.post("", response_model=TrailerOut, status_code=status.HTTP_201_CREATED, dependencies=[Depends(FLEET_WRITE)])
async def create_trailer(payload: TrailerCreate, db: AsyncSession = Depends(get_db)):
    return await TrailerService(db).create(payload)


@router.patch("/{trailer_id}", response_model=TrailerOut, dependencies=[Depends(FLEET_WRITE)])
async def update_trailer(trailer_id: str, payload: TrailerUpdate, db: AsyncSession = Depends(get_db)):
    return await TrailerService(db).update(trailer_id, payload)


@router.delete("/{trailer_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(FLEET_WRITE)])
async def delete_trailer(trailer_id: str, db: AsyncSession = Depends(get_db)):
    await TrailerService(db).delete(trailer_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
