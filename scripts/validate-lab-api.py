"""Real HTTP + PostgreSQL + lab-target integration; only in the disposable lab API."""

import asyncio
import concurrent.futures
import http.client
import json
import secrets
import time
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import database_connect_args
from app.models import Campaign, Target, User
from app.services.authentication import AuthenticationService
from app.services.rate_limit import InMemoryRateLimiter
from app.services.totp import totp_for_step


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


async def prepare(email: str, password: str) -> str:
    settings = get_settings()
    require(
        str(settings.lab_policy_file) == "/run/authlab/lab-policy.json",
        "Not lab integration",
    )
    require(settings.database_url is not None, "Database unavailable")
    engine = create_async_engine(
        settings.database_url.get_secret_value(),
        connect_args=database_connect_args(settings),
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as db:
            require(
                await db.scalar(select(User.id).limit(1)) is None,
                "Fixture already initialized; use fresh disposable DB",
            )
            service = AuthenticationService(settings, InMemoryRateLimiter())
            secret, _ = await service.bootstrap_initial_admin(
                db,
                email=email,
                display_name="Synthetic integration operator",
                password=password,
            )
            return secret
    finally:
        await engine.dispose()


async def campaign(target_id: str, owner_id: str) -> str:
    from uuid import UUID

    settings = get_settings()
    require(settings.database_url is not None, "Database unavailable")
    engine = create_async_engine(
        settings.database_url.get_secret_value(),
        connect_args=database_connect_args(settings),
    )
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as db:
            target = await db.get(Target, UUID(target_id))
            require(target is not None, "Target missing")
            value = Campaign(
                target_id=target.id,
                created_by_id=UUID(owner_id),
                name="Synthetic fixture",
                status="queued",
            )
            db.add(value)
            await db.commit()
            return str(value.id)
    finally:
        await engine.dispose()


async def probe_count(campaign_id: str) -> int:
    from uuid import UUID

    settings = get_settings()
    require(settings.database_url is not None, "Database unavailable")
    engine = create_async_engine(
        settings.database_url.get_secret_value(),
        connect_args=database_connect_args(settings),
    )
    try:
        async with async_sessionmaker(engine)() as db:
            return int(
                await db.scalar(
                    select(Campaign.probe_count).where(Campaign.id == UUID(campaign_id))
                )
            )
    finally:
        await engine.dispose()


def main() -> None:
    email = f"integration-{uuid4()}@example.invalid"
    password = secrets.token_urlsafe(48)
    secret = asyncio.run(prepare(email, password))
    session_headers = {
        "Origin": "http://127.0.0.1:8000",
        "Content-Type": "application/json",
    }

    def request(
        method: str,
        path: str,
        payload: object | None = None,
        authenticated: bool = True,
    ):
        connection = http.client.HTTPConnection("127.0.0.1", 8000, timeout=8)
        try:
            headers = (
                session_headers
                if authenticated
                else {
                    "Origin": session_headers["Origin"],
                    "Content-Type": "application/json",
                }
            )
            connection.request(
                method,
                path,
                body=json.dumps(payload) if payload is not None else None,
                headers=headers,
            )
            response = connection.getresponse()
            data = json.loads(response.read())
            return response.status, data, response.getheader("set-cookie")
        finally:
            connection.close()

    status, auth, cookie = request(
        "POST",
        "/api/auth/login",
        {
            "email": email,
            "password": password,
            "mfa_code": totp_for_step(secret, int(time.time() // 30)),
        },
    )
    require(status == 200 and cookie is not None, "Synthetic login failed")
    session_headers["Cookie"] = cookie.split(";", 1)[0]
    session_headers["X-CSRF-Token"] = auth["csrf_token"]
    require(
        request("POST", "/api/admin/environments", {"name": "Synthetic"}, False)[0] == 401,
        "Anonymous mutation accepted",
    )
    status, environment, _ = request(
        "POST", "/api/admin/environments", {"name": "Synthetic", "status": "active"}
    )
    require(status == 201, "Environment registration failed")
    for profile in ("juice-shop", "synthetic-ssh"):
        path = f"/api/admin/environments/{environment['id']}/targets"
        require(
            request(
                "POST",
                path,
                {
                    "profile_key": profile,
                    "authorization_ref": "synthetic-approval",
                    "host": "127.0.0.1",
                },
            )[0]
            == 422,
            "Free host accepted",
        )
        status, target, _ = request(
            "POST",
            path,
            {
                "profile_key": profile,
                "authorization_ref": "synthetic-approval",
                "enabled": True,
            },
        )
        require(status == 201, "Target registration failed")
        campaign_id = asyncio.run(campaign(target["id"], auth["user"]["id"]))
        ids = {
            "environment_id": environment["id"],
            "target_id": target["id"],
            "campaign_id": campaign_id,
        }
        require(
            request("POST", "/api/lab/probe", ids)[0] == 403,
            "Unapproved campaign accepted",
        )
        approval = f"/api/admin/campaigns/{campaign_id}/target-authorization"
        require(
            request("PUT", approval, {"enabled": True})[0] == 200,
            "Campaign approval failed",
        )
        status, result, _ = request("POST", "/api/lab/probe", ids)
        require(status == 200, f"Real {profile} observation failed")
        require(
            result["protocol"] == ("http" if profile == "juice-shop" else "ssh"),
            "Unexpected protocol",
        )
        require(
            result["status"] == (200 if profile == "juice-shop" else None),
            "Unexpected target response",
        )
        require(
            request("PATCH", path + f"/{target['id']}", {"enabled": False})[0] == 200,
            "Disable target failed",
        )
        require(request("POST", "/api/lab/probe", ids)[0] == 403, "Disabled target accepted")
        require(
            request("PATCH", path + f"/{target['id']}", {"enabled": True})[0] == 200,
            "Enable target failed",
        )
        # Budget defaults to 20. One used above; exactly 19 further calls may succeed.
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            statuses = list(
                pool.map(
                    lambda _, reference=ids: request("POST", "/api/lab/probe", reference)[0],
                    range(23),
                )
            )
        require(all(status in {200, 403} for status in statuses), "Unexpected HTTP failure")
        require(asyncio.run(probe_count(campaign_id)) == 20, "Atomic campaign budget failed")
        require(
            statuses.count(200) <= 19 and statuses.count(403) >= 4,
            "Campaign budget exceeded",
        )
        if profile == "juice-shop":
            require(statuses.count(200) == 19, "HTTP observations failed")
        # SSH may close unauthenticated banner connections under MaxStartups or
        # PerSourcePenalties. Preserve those protections; failures consume quota.
        require(
            request("POST", "/api/lab/probe", ids)[0] == 403,
            "Exhausted budget accepted",
        )
        require(request("PUT", approval, {"enabled": False})[0] == 200, "Revoke failed")
    require(
        request(
            "PATCH",
            f"/api/admin/environments/{environment['id']}",
            {"status": "disabled"},
        )[0]
        == 200,
        "Disable environment failed",
    )
    print(
        "PASS real API/PG: session+CSRF, admin registration, ID-only dispatch, "
        "both targets, denial/revocation, atomic budget 20"
    )


if __name__ == "__main__":
    main()
