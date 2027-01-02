"""HTTP authorization, CSRF and closed-ID contracts around the Web Engine."""

import asyncio
import time
from uuid import uuid4

from sqlalchemy import select

from app.engines.web.client import WebEngine
from app.models import Campaign, Environment, Target, User
from app.services.lab_policy import LabPolicy, TargetProfile
from app.services.totp import totp_for_step
from tests.test_auth_api import auth_system as auth_system
from tests.test_auth_api import login


def test_web_session_api_authorization_csrf_free_input_and_revocation(auth_system):
    client, factory, _, _, secret, _ = auth_system
    profile = TargetProfile(
        host="controlled",
        port=8080,
        protocol="http",
        enabled=True,
        addresses=("10.253.91.20",),
        networks=("10.253.91.0/24",),
    )
    policy = LabPolicy(enabled=True, web_enabled=True, profiles={"controlled": profile})
    client.app.state.web_engine = WebEngine(policy)

    async def prepare():
        async with factory() as db:
            user_id = await db.scalar(
                select(User.id).where(User.email_normalized == "admin@example.invalid")
            )
            environment = Environment(owner_user_id=user_id, name="web-fixture")
            db.add(environment)
            await db.flush()
            target = Target(
                environment_id=environment.id,
                host=profile.host,
                port=profile.port,
                protocol="http",
                profile_key="controlled",
                enabled=True,
                authorization_ref="synthetic-approval",
            )
            db.add(target)
            await db.flush()
            campaign = Campaign(
                target_id=target.id,
                created_by_id=user_id,
                name="web-fixture",
                status="queued",
                lab_authorized=True,
            )
            db.add(campaign)
            await db.flush()
            payload = {
                "environment_id": str(environment.id),
                "target_id": str(target.id),
                "campaign_id": str(campaign.id),
            }
            await db.commit()
            return payload

    payload = asyncio.run(prepare())
    assert (
        client.post(
            "/api/lab/web/sessions", json=payload, headers={"Origin": "http://testserver"}
        ).status_code
        == 401
    )
    logged = login(
        client, "synthetic admin password 7!", totp_for_step(secret, int(time.time() // 30))
    )
    headers = {"Origin": "http://testserver", "X-CSRF-Token": logged.json()["csrf_token"]}
    assert client.post("/api/lab/web/sessions", json=payload).status_code == 403
    assert (
        client.post(
            "/api/lab/web/sessions",
            json={**payload, "url": "http://outside.invalid"},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/lab/web/sessions", json={**payload, "campaign_id": str(uuid4())}, headers=headers
        ).status_code
        == 403
    )
    created = client.post("/api/lab/web/sessions", json=payload, headers=headers)
    assert created.status_code == 200
    client_id = created.json()["synthetic_client_id"]
    observed = {**payload, "synthetic_client_id": client_id}
    assert (
        client.post(
            "/api/lab/web/observe", json={**observed, "headers": {}}, headers=headers
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/lab/web/observe",
            json={**observed, "scenario": "credential_login"},
            headers=headers,
        ).status_code
        == 422
    )
    endpoint = f"/api/lab/web/sessions/{client_id}/revoke"
    assert client.post(endpoint, json=payload, headers=headers).status_code == 204
    assert client.post("/api/lab/web/observe", json=observed, headers=headers).status_code == 403
    assert (
        client.post(
            f"/api/lab/web/sessions/{uuid4()}/revoke", json=payload, headers=headers
        ).status_code
        == 403
    )
