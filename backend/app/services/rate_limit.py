"""Distributed Redis limiter and a development/test-only in-process implementation."""

import asyncio
import hashlib
import time
from collections.abc import Awaitable
from typing import Any, Protocol, cast

from redis.asyncio import Redis


class RateLimiter(Protocol):
    async def allow(
        self, namespace: str, identity: str, limit: int, window_seconds: int
    ) -> bool: ...


class InMemoryRateLimiter:
    """Single-process limiter for development and deterministic tests only."""

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._events: dict[str, list[float]] = {}

    async def allow(self, namespace: str, identity: str, limit: int, window_seconds: int) -> bool:
        key = f"{namespace}:{identity}"
        now = time.monotonic()
        async with self._lock:
            recent = [
                timestamp
                for timestamp in self._events.get(key, [])
                if now - timestamp < window_seconds
            ]
            if len(recent) >= limit:
                self._events[key] = recent
                return False
            recent.append(now)
            self._events[key] = recent
            return True


class RedisRateLimiter:
    _SCRIPT = """
    local current = redis.call('INCR', KEYS[1])
    if current == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
    return current
    """

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def allow(self, namespace: str, identity: str, limit: int, window_seconds: int) -> bool:
        key_hash = hashlib.sha256(identity.encode("utf-8")).hexdigest()
        count = await cast(
            Awaitable[Any],
            self._redis.eval(
                self._SCRIPT,
                1,
                f"auth-rate:{namespace}:{key_hash}",
                str(window_seconds),
            ),
        )
        return int(count) <= limit
