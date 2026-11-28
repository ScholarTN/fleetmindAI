from typing import Any, Generic, TypeVar

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache
from app.core.exceptions import ConflictError, NotFoundError
from app.repositories.base import BaseRepository

ModelT = TypeVar("ModelT")


class CRUDService(Generic[ModelT]):
    """Shared CRUD behaviour; subclasses add domain rules."""

    repository_cls: type[BaseRepository]
    entity_name: str = "Record"
    unique_fields: tuple[str, ...] = ()

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = self.repository_cls(db)

    async def get(self, obj_id: str) -> ModelT:
        obj = await self.repo.get(obj_id)
        if obj is None or getattr(obj, "is_active", True) is False:
            raise NotFoundError(f"{self.entity_name} not found.")
        return obj

    async def list(self, filters: dict[str, Any] | None = None, search: str | None = None,
                   limit: int = 100, offset: int = 0) -> tuple[list[ModelT], int]:
        items = await self.repo.list(filters=filters, search=search, limit=limit, offset=offset)
        total = await self.repo.count(filters=filters, search=search)
        return items, total

    async def _ensure_unique(self, data: dict[str, Any], current: Any | None = None) -> None:
        for field in self.unique_fields:
            value = data.get(field)
            if value is None or (current is not None and getattr(current, field) == value):
                continue
            if await self.repo.get_by(**{field: value}):
                raise ConflictError(f"{self.entity_name} with {field.replace('_', ' ')} '{value}' already exists.")

    async def create(self, payload: BaseModel | dict[str, Any]) -> ModelT:
        data = payload.model_dump() if isinstance(payload, BaseModel) else dict(payload)
        await self._ensure_unique(data)
        obj = await self.repo.create(self.repo.model(**data))
        await cache.invalidate("analytics:")
        return obj

    async def update(self, obj_id: str, payload: BaseModel | dict[str, Any]) -> ModelT:
        obj = await self.get(obj_id)
        data = payload.model_dump(exclude_unset=True) if isinstance(payload, BaseModel) else dict(payload)
        await self._ensure_unique(data, current=obj)
        obj = await self.repo.update(obj, data)
        await cache.invalidate("analytics:")
        return obj

    async def delete(self, obj_id: str) -> None:
        obj = await self.get(obj_id)
        await self.repo.delete(obj)
        await cache.invalidate("analytics:")
