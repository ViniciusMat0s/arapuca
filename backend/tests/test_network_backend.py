"""Backend authorization, persisted budgets and real SSH evidence integration."""

import asyncio
import time
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.engines.network.errors import ErrorCode, NetworkAuditError, ScopeDenied
from app.engines.network.models import NetworkOperation, NetworkScope
from app.models import Campaign, Environment, Target
from app.models import TestEvent as StoredEvent
from app.services.lab_policy import LabPolicy
from app.services.network_audit import execute_audit
from app.services.totp import totp_for_step
from tests.network_fixtures import controlled_ssh
from tests.test_auth_api import auth_system as auth_system
from tests.test_auth_api import login
from tests.test_persistence import db_session as db_session
from tests.test_web_dispatch import configure


async def prepare(db, access):
    profile = access.grant.profile
    policy = LabPolicy(enabled=True, network_enabled=True, profiles={"controlled": profile})
    _, web_scope = await configure(db, profile, policy)
    return policy, NetworkScope(**web_scope.model_dump())


async def test_real_ssh_backend_persists_only_closed_evidence_and_shared_budget(db_session):
    async with controlled_ssh() as (access, secrets, state, _):
        policy, scope = await prepare(db_session, access)
        validated = await execute_audit(
            db_session, policy, secrets, scope, NetworkOperation.VALIDATE
        )
        assert validated.status == "preflight_validated" and state["connections"] == 0
        result = await execute_audit(
            db_session, policy, secrets, scope, NetworkOperation.CONFIGURATION
        )
        assert all(check.observed for check in result.checks)
        with pytest.raises(NetworkAuditError) as denied:
            await execute_audit(db_session, policy, secrets, scope, NetworkOperation.EVENTS)
        assert denied.value.code == ErrorCode.BUDGET_DENIED
        await asyncio.sleep(1.01)
        await execute_audit(db_session, policy, secrets, scope, NetworkOperation.EVENTS)
        rows = (await db_session.scalars(select(StoredEvent))).all()
        assert len(rows) == state["connections"] == 2
        data = str([row.sanitized_metadata for row in rows])
        assert secrets.credentials.private_key.get_secret_value() not in data
        assert "synthetic-auditor" not in data and access.grant.profile.host not in data
        assert all(row.sanitized_metadata["context"]["worker_id"] is None for row in rows)
        environment = await db_session.get(Environment, scope.environment_id)
        campaign = await db_session.get(Campaign, scope.campaign_id)
        assert environment.network_request_count == campaign.probe_count == 2
        assert environment.web_request_count == 0


@pytest.mark.parametrize(
    "change",
    ["target-disabled", "campaign-unapproved", "wrong-user", "wrong-port", "disabled-policy"],
)
async def test_backend_denies_unapproved_scope_before_secrets_or_ssh(db_session, change):
    async with controlled_ssh() as (access, secrets, state, _):
        policy, scope = await prepare(db_session, access)
        if change == "target-disabled":
            (await db_session.get(Target, scope.target_id)).enabled = False
        if change == "campaign-unapproved":
            (await db_session.get(Campaign, scope.campaign_id)).lab_authorized = False
        if change == "wrong-user":
            scope = scope.model_copy(update={"user_id": uuid4()})
        if change == "wrong-port":
            (await db_session.get(Target, scope.target_id)).port = 1
        if change == "disabled-policy":
            policy = policy.model_copy(update={"network_enabled": False})
        await db_session.commit()
        with pytest.raises(ScopeDenied):
            await execute_audit(db_session, policy, secrets, scope, NetworkOperation.CONFIGURATION)
        assert state["connections"] == secrets.loads == 0


async def test_network_api_positive_real_ssh_and_negative_boundaries(auth_system):
    client, factory, _, _, secret, _ = auth_system
    async with controlled_ssh() as (access, secrets, state, _):
        profile = access.grant.profile
        policy = LabPolicy(enabled=True, network_enabled=True, profiles={"controlled": profile})
        client.app.state.lab_policy = policy
        client.app.state.network_secrets = secrets

        async def seed():
            from app.models import User

            async with factory() as db:
                owner = await db.scalar(
                    select(User.id).where(User.email_normalized == "admin@example.invalid")
                )
                environment = Environment(owner_user_id=owner, name="ssh-api-fixture")
                db.add(environment)
                await db.flush()
                target = Target(
                    environment_id=environment.id,
                    host=profile.host,
                    port=profile.port,
                    protocol="ssh",
                    profile_key="controlled",
                    enabled=True,
                    authorization_ref="synthetic-approval",
                )
                db.add(target)
                await db.flush()
                campaign = Campaign(
                    target_id=target.id,
                    created_by_id=owner,
                    name="ssh-api-fixture",
                    status="queued",
                    lab_authorized=True,
                )
                db.add(campaign)
                await db.flush()
                payload = dict(
                    environment_id=str(environment.id),
                    target_id=str(target.id),
                    campaign_id=str(campaign.id),
                    operation="configuration",
                )
                await db.commit()
                return payload

        payload = await seed()
        origin = {"Origin": "http://testserver"}
        assert (
            client.post("/api/lab/network/audit", json=payload, headers=origin).status_code == 401
        )
        logged = login(
            client, "synthetic admin password 7!", totp_for_step(secret, int(time.time() // 30))
        )
        headers = {**origin, "X-CSRF-Token": logged.json()["csrf_token"]}
        assert client.post("/api/lab/network/audit", json=payload).status_code == 403
        assert (
            client.post(
                "/api/lab/network/audit",
                json={**payload, "url": "http://outside.invalid"},
                headers=headers,
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/lab/network/audit",
                json={**payload, "target_id": str(uuid4())},
                headers=headers,
            ).status_code
            == 403
        )
        response = await asyncio.to_thread(
            client.post, "/api/lab/network/audit", json=payload, headers=headers
        )
        assert response.status_code == 200
        assert all(check["observed"] for check in response.json()["checks"])
        assert state["connections"] == 1
        assert secrets.credentials.private_key.get_secret_value() not in response.text
        denied = client.post(
            "/api/lab/network/audit", json={**payload, "operation": "events"}, headers=headers
        )
        assert denied.status_code == 403 and state["connections"] == 1
