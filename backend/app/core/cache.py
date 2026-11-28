"""
Small JSON cache. Uses Redis when it is reachable and silently falls back to
an in-process TTL dictionary otherwise, so the API never fails because the
cache is down.
"""
import json
import time
from typing import Any

from app.core.config import settings
from app.core.logging import logger

try:
    import redis.asyncio as aioredis
except ImportError:  # pragma: no cover
    aioredis = None


class Cache:
    def __init__(self) -> None:
        self._redis = None
        self._redis_checked_at = 0.0
        self._memory: dict[str, tuple[float, str]] = {}

    async def _client(self):
        if aioredis is None or settings.ENVIRONMENT == "testing":
            return None
        if self._redis is not None:
            return self._redis
        # Retry a failed connection at most every 30 seconds.
        if time.monotonic() - self._redis_checked_at < 30:
            return None
        self._redis_checked_at = time.monotonic()
        try:
            client = aioredis.from_url(settings.REDIS_URL, socket_connect_timeout=1)
            await client.ping()
            self._redis = client
            logger.info("Redis cache connected")
        except Exception:
            logger.warning("Redis unavailable — using in-memory cache")
        return self._redis

    @property
    def backend(self) -> str:
        return "redis" if self._redis is not None else "memory"

    async def get(self, key: str) -> Any | None:
        client = await self._client()
        if client is not None:
            try:
                raw = await client.get(key)
                return json.loads(raw) if raw else None
            except Exception:
                self._redis = None
        item = self._memory.get(key)
        if item and item[0] > time.monotonic():
            return json.loads(item[1])
        return None

    async def set(self, key: str, value: Any, ttl: int | None = None) -> None:
        ttl = ttl or settings.CACHE_TTL_SECONDS
        raw = json.dumps(value, default=str)
        client = await self._client()
        if client is not None:
            try:
                await client.set(key, raw, ex=ttl)
                return
            except Exception:
                self._redis = None
        self._memory[key] = (time.monotonic() + ttl, raw)

    async def invalidate(self, prefix: str = "") -> None:
        client = await self._client()
        if client is not None:
            try:
                async for key in client.scan_iter(f"{prefix}*"):
                    await client.delete(key)
            except Exception:
                self._redis = None
        for key in [k for k in self._memory if k.startswith(prefix)]:
            self._memory.pop(key, None)


cache = Cache()
