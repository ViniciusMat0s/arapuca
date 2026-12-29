"""Run via stdin in the disposable PROMPT 08-A backend; never against the baseline."""

import argparse
import asyncio
import hashlib
import json
import sys
import urllib.error
import urllib.request
from importlib.metadata import version
from uuid import UUID

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.services.rate_limit import RedisRateLimiter


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def readiness(expected: int) -> None:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/health/ready", timeout=5) as response:
            status = response.status
            body = json.load(response)
    except urllib.error.HTTPError as error:
        status = error.code
        body = json.load(error)
    require(status == expected, "Unexpected readiness status")
    require(body["checks"]["database"] == "ok", "Disposable PostgreSQL is unavailable")
    require(
        body["checks"]["redis"] == ("ok" if expected == 200 else "unavailable"),
        "Unexpected cache readiness",
    )


async def validate(phase: str, run_id: str) -> None:
    prefix = f"authlab-08a:{run_id}"
    identity = "synthetic-client.example.invalid"
    async with Redis.from_url(
        "redis://redis:6379/0", socket_connect_timeout=2, socket_timeout=2
    ) as client:
        limiter = RedisRateLimiter(client)
        if phase == "unavailable":
            readiness(503)
            try:
                await limiter.allow(prefix, identity, 3, 30)
            except RedisError:
                print("PASS readiness 503; limiter propagates cache failure without allowing")
                return
            raise RuntimeError("Limiter did not fail on cache outage")

        readiness(200)
        require(bool(await client.ping()), "PING failed")
        info = await client.info("server")
        require(info.get("valkey_version") == "8.1.13", "Unexpected Valkey version")
        persistence = await client.info("persistence")
        require(persistence["aof_enabled"] == 1, "AOF disabled")
        require(persistence["aof_last_write_status"] == "ok", "AOF write failed")
        marker = f"{prefix}:persistent"
        counter_namespace = f"{prefix}:persisted-limit"
        if phase == "write":
            require(
                await client.set(marker, "synthetic-persistence-marker", nx=True), "Reused run ID"
            )
            require(
                await limiter.allow(counter_namespace, identity, 1, 3600), "Initial limit denied"
            )
            # Separate clients exercise distributed atomic Lua INCR/EXPIRE behavior.
            async with Redis.from_url("redis://redis:6379/0") as second:
                second_limiter = RedisRateLimiter(second)
                results = await asyncio.gather(
                    *(limiter.allow(prefix, identity, 3, 30) for _ in range(6)),
                    *(second_limiter.allow(prefix, identity, 3, 30) for _ in range(6)),
                )
            require(sum(results) == 3, "Concurrent rate limit is not enforced")
            key_hash = hashlib.sha256(identity.encode()).hexdigest()
            require(0 < await client.ttl(f"auth-rate:{prefix}:{key_hash}") <= 30, "Missing TTL")
            expiry_namespace = f"{prefix}:expiry"
            require(await limiter.allow(expiry_namespace, identity, 1, 1), "First request denied")
            require(not await limiter.allow(expiry_namespace, identity, 1, 1), "Excess allowed")
            await asyncio.sleep(1.2)
            require(
                await limiter.allow(expiry_namespace, identity, 1, 1), "Expiry did not reset limit"
            )
            # Wait beyond appendfsync everysec before the external recreation.
            await asyncio.sleep(1.2)
            print(
                f"PASS redis.asyncio {version('redis')}; startup/readiness; "
                "Lua concurrency 3/12; TTL; AOF write"
            )
        else:
            require(await client.get(marker) == b"synthetic-persistence-marker", "Marker lost")
            require(
                not await limiter.allow(counter_namespace, identity, 1, 3600),
                "Persisted rate limit lost",
            )
            await client.delete(marker)
            key_hash = hashlib.sha256(identity.encode()).hexdigest()
            await client.delete(f"auth-rate:{counter_namespace}:{key_hash}")
            print("PASS recreation/startup/readiness; marker and rate limit persisted")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("write", "verify", "unavailable"))
    parser.add_argument("run_id", type=UUID)
    args = parser.parse_args()
    try:
        asyncio.run(validate(args.phase, str(args.run_id)))
    except (RuntimeError, RedisError, OSError, ValueError, KeyError) as error:
        # Never print connection strings, server replies, or exception payloads.
        print(f"FAIL Valkey validation ({type(error).__name__})", file=sys.stderr)
        sys.exit(1)
