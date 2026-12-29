"""Bounded, sanitized PostgreSQL and Redis readiness checks."""

import asyncio
from typing import Protocol

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.core.config import Settings
from app.core.database import database_connect_args


class ReadinessChecker(Protocol):
    """Interface used by the health endpoint and its isolated tests."""

    async def check(self) -> dict[str, bool]: ...

    async def close(self) -> None: ...


class DependencyReadiness:
    """Probe configured dependencies without returning connection details to clients."""

    def __init__(self, settings: Settings) -> None:
        self._timeout = settings.readiness_timeout_seconds
        self._engine: AsyncEngine | None = None
        self._redis: Redis | None = None

        if settings.database_url is not None:
            self._engine = create_async_engine(
                settings.database_url.get_secret_value(),
                pool_pre_ping=True,
                connect_args={"timeout": self._timeout, **database_connect_args(settings)},
            )
        if settings.redis_url is not None:
            self._redis = Redis.from_url(
                settings.redis_url.get_secret_value(),
                socket_connect_timeout=self._timeout,
                socket_timeout=self._timeout,
                decode_responses=False,
            )

    async def _check_database(self) -> bool:
        if self._engine is None:
            return False
        try:
            async with asyncio.timeout(self._timeout):
                async with self._engine.connect() as connection:
                    await connection.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    async def _check_redis(self) -> bool:
        if self._redis is None:
            return False
        try:
            async with asyncio.timeout(self._timeout):
                return bool(await self._redis.ping())
        except Exception:
            return False

    async def check(self) -> dict[str, bool]:
        database, redis = await asyncio.gather(self._check_database(), self._check_redis())
        return {"database": database, "redis": redis}

    async def close(self) -> None:
        if self._engine is not None:
            await self._engine.dispose()
        if self._redis is not None:
            await self._redis.aclose()
