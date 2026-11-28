from collections.abc import Sequence
from typing import Any, Generic, TypeVar

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from app.core.database import Base

ModelT = TypeVar("ModelT", bound=Base)


class BaseRepository(Generic[ModelT]):
    """Generic async data access for one model. Never commits — the request
    session (see `get_db`) owns the transaction boundary."""

    model: type[ModelT]
    search_fields: tuple[str, ...] = ()
    default_order: tuple[str, ...] = ("created_at",)
    soft_delete: bool = False

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    # ── queries ─────────────────────────────────────────────────────────────
    def _base_query(self) -> Select:
        q = select(self.model)
        if self.soft_delete:
            q = q.where(self.model.is_active.is_(True))
        return q

    def _apply_filters(self, q: Select, filters: dict[str, Any] | None, search: str | None) -> Select:
        for field, value in (filters or {}).items():
            if value is None:
                continue
            column = getattr(self.model, field)
            q = q.where(column.in_(value)) if isinstance(value, (list, tuple, set)) else q.where(column == value)
        if search and self.search_fields:
            term = f"%{search.strip()}%"
            q = q.where(or_(*(getattr(self.model, f).ilike(term) for f in self.search_fields)))
        return q

    async def get(self, obj_id: str) -> ModelT | None:
        return await self.db.get(self.model, obj_id)

    async def get_by(self, **kwargs: Any) -> ModelT | None:
        q = select(self.model)
        for field, value in kwargs.items():
            q = q.where(getattr(self.model, field) == value)
        return (await self.db.execute(q.limit(1))).scalar_one_or_none()

    async def list(
        self,
        filters: dict[str, Any] | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
        order_by: Sequence[Any] | None = None,
    ) -> list[ModelT]:
        q = self._apply_filters(self._base_query(), filters, search)
        order = order_by or [getattr(self.model, f) for f in self.default_order]
        q = q.order_by(*order).offset(offset).limit(limit)
        return list((await self.db.execute(q)).scalars().all())

    async def count(self, filters: dict[str, Any] | None = None, search: str | None = None) -> int:
        q = self._apply_filters(self._base_query(), filters, search)
        return await self.db.scalar(select(func.count()).select_from(q.subquery())) or 0

    # ── commands ────────────────────────────────────────────────────────────
    async def create(self, obj: ModelT) -> ModelT:
        self.db.add(obj)
        await self.db.flush()
        await self.db.refresh(obj)
        return obj

    async def update(self, obj: ModelT, data: dict[str, Any]) -> ModelT:
        for field, value in data.items():
            setattr(obj, field, value)
        await self.db.flush()
        await self.db.refresh(obj)
        return obj

    async def delete(self, obj: ModelT) -> None:
        if self.soft_delete:
            obj.is_active = False
            await self.db.flush()
        else:
            await self.db.delete(obj)
            await self.db.flush()
