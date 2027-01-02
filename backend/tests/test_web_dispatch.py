"""Real HTTP and SQL authorization/quota/evidence integration of the complete engine."""

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.engines.web.client import WebEngine
from app.engines.web.models import Failure, ProtectionState, Scenario, Scope
from app.engines.web.session_manager import SessionManager
from app.models import (
    Campaign,
    Environment,
    Permission,
    Role,
    RolePermission,
    Target,
    UserRole,
)
from app.models import TestEvent as StoredEvent
from app.services.lab_policy import LabDenied
from tests.test_persistence import create_owner
from tests.test_persistence import db_session as db_session
from tests.web_fixtures import controlled_server


async def configure(db, profile, policy):
    user, environment = await create_owner(db)
    role = Role(role_key="web_observer", display_name="Synthetic observer")
    permission = Permission(permission_key="campaigns:run", description="Observe approved lab")
    db.add_all([role, permission])
    await db.flush()
    db.add_all(
        [
            UserRole(user_id=user.id, role_id=role.id),
            RolePermission(role_id=role.id, permission_id=permission.id),
        ]
    )
    target = Target(
        environment_id=environment.id,
        host=profile.host,
        port=profile.port,
        protocol=profile.protocol,
        profile_key="controlled",
        enabled=True,
        authorization_ref="synthetic-fixture-approval",
    )
    db.add(target)
    await db.flush()
    campaign = Campaign(
        target_id=target.id,
        created_by_id=user.id,
        name="Synthetic observer",
        status="queued",
        lab_authorized=True,
    )
    db.add(campaign)
    await db.flush()
    scope = Scope(
        user_id=user.id, environment_id=environment.id, target_id=target.id, campaign_id=campaign.id
    )
    await db.commit()
    return WebEngine(policy), scope


async def test_real_dispatch_evidence_session_cookie_and_shared_rate(db_session):
    async with controlled_server() as (profile, policy, requests):
        engine, scope = await configure(db_session, profile, policy)
        client = await engine.create_session(db_session, scope)
        result = await engine.observe(db_session, scope, client, Scenario.SENSITIVE)
        assert result.event.response.status == 200
        with pytest.raises(LabDenied):
            await engine.observe(db_session, scope, client, Scenario.LANDING)
        assert len(requests) == 1
        await asyncio.sleep(1.01)
        await engine.observe(db_session, scope, client, Scenario.LANDING)
        assert b"cookie: synthetic=fixture-private" in requests[-1].lower()
        assert b"fixture-private" not in requests[0]
        rows = (await db_session.scalars(select(StoredEvent))).all()
        serialized = str([row.sanitized_metadata for row in rows])
        assert "fixture-private" not in serialized and "example.invalid" not in serialized
        assert all(row.sanitized_metadata["event"]["worker_id"] is None for row in rows)
        assert all(row.sanitized_metadata["analysis"]["limitations"] for row in rows)
        environment = await db_session.get(Environment, scope.environment_id)
        campaign = await db_session.get(Campaign, scope.campaign_id)
        assert environment.web_request_count == campaign.probe_count == 2
        await engine.aclose()


@pytest.mark.parametrize(
    "redirect",
    [
        b"http://169.254.169.254/",
        b"//outside.invalid/",
        b"/unknown",
        b"/__authlab__/control?password=private",
    ],
)
async def test_redirect_to_prohibited_destination_never_connected(db_session, redirect):
    async with controlled_server(redirect=redirect) as (profile, policy, requests):
        profile = profile.model_copy(update={"web_redirect_limit": 1})
        policy = policy.model_copy(update={"profiles": {"controlled": profile}})
        engine, scope = await configure(db_session, profile, policy)
        client = await engine.create_session(db_session, scope)
        result = await engine.observe(db_session, scope, client, Scenario.REDIRECT)
        assert result.event.failure == Failure.REDIRECT and len(requests) == 1
        assert result.analysis.state == ProtectionState.INCONCLUSIVE


@pytest.mark.parametrize("limit", [0, 1])
async def test_redirect_zero_default_or_controlled_hop(db_session, limit):
    async with controlled_server() as (profile, policy, requests):
        profile = profile.model_copy(update={"web_redirect_limit": limit})
        policy = policy.model_copy(update={"profiles": {"controlled": profile}})
        engine, scope = await configure(db_session, profile, policy)
        client = await engine.create_session(db_session, scope)
        result = await engine.observe(db_session, scope, client, Scenario.REDIRECT)
        assert len(requests) == limit + 1
        assert (
            (result.event.failure == Failure.REDIRECT)
            if limit == 0
            else result.event.response.status == 200
        )


@pytest.mark.parametrize(
    "change",
    [
        "disabled-target",
        "disabled-environment",
        "unapproved",
        "foreign-user",
        "wrong-campaign",
        "forbidden-scenario",
        "disabled-engine",
        "expired",
        "revoked",
    ],
)
async def test_dispatch_rejects_changed_authorization_before_io(db_session, change):
    async with controlled_server() as (profile, policy, requests):
        engine, scope = await configure(db_session, profile, policy)
        client = await engine.create_session(db_session, scope)
        if change == "disabled-target":
            (await db_session.get(Target, scope.target_id)).enabled = False
        if change == "disabled-environment":
            (await db_session.get(Environment, scope.environment_id)).status = "disabled"
        if change == "unapproved":
            (await db_session.get(Campaign, scope.campaign_id)).lab_authorized = False
        if change == "foreign-user":
            scope = scope.model_copy(update={"user_id": uuid4()})
        if change == "wrong-campaign":
            scope = scope.model_copy(update={"campaign_id": uuid4()})
        if change == "forbidden-scenario":
            profile = profile.model_copy(update={"web_scenarios": ()})
            engine.policy = policy.model_copy(update={"profiles": {"controlled": profile}})
            engine.resolver.policy = engine.policy
        if change == "disabled-engine":
            engine.policy = policy.model_copy(update={"web_enabled": False})
        if change == "expired":
            engine.sessions.get(client, scope, profile).deadline = 0
        if change == "revoked":
            engine.sessions.revoke(client, scope)
        await db_session.commit()
        with pytest.raises(LabDenied):
            await engine.observe(db_session, scope, client, Scenario.LANDING)
        assert not requests


@pytest.mark.parametrize("budget", ["campaign", "environment"])
async def test_durable_volume_budget_cannot_be_reset_by_new_engine_or_client(db_session, budget):
    async with controlled_server() as (profile, policy, requests):
        policy = policy.model_copy(
            update={"max_probes_per_campaign": 1}
            if budget == "campaign"
            else {"web_max_requests_per_environment": 1}
        )
        engine, scope = await configure(db_session, profile, policy)
        client = await engine.create_session(db_session, scope)
        assert (await engine.observe(db_session, scope, client, Scenario.LANDING)).event.response
        await asyncio.sleep(1.01)
        replacement = WebEngine(policy)
        other = await replacement.create_session(db_session, scope)
        with pytest.raises(LabDenied):
            await replacement.observe(db_session, scope, other, Scenario.LANDING)
        assert len(requests) == 1


async def test_expiry_during_real_io_does_not_store_cookies_or_success(db_session):
    async with controlled_server(delay=1.2) as (profile, policy, requests):
        policy = policy.model_copy(update={"timeout_seconds": 2})
        engine, scope = await configure(db_session, profile, policy)
        engine.sessions = SessionManager(ttl_seconds=1)
        client = await engine.create_session(db_session, scope)
        result = await engine.observe(db_session, scope, client, Scenario.SENSITIVE)
        assert result.event.failure == Failure.SESSION and result.event.response is None
        assert len(requests) == 1


async def test_dns_changed_before_controlled_redirect_hop_is_denied(db_session, monkeypatch):
    from app.engines.web import client as transport

    async with controlled_server() as (profile, policy, requests):
        original = transport.resolve_profile
        calls = []

        async def resolve_once(value):
            calls.append(True)
            if len(calls) > 1:
                value.check_addresses({"169.254.169.254"})
            return await original(value)

        monkeypatch.setattr(transport, "resolve_profile", resolve_once)
        profile = profile.model_copy(update={"web_redirect_limit": 1})
        policy = policy.model_copy(update={"profiles": {"controlled": profile}})
        engine, scope = await configure(db_session, profile, policy)
        client = await engine.create_session(db_session, scope)
        result = await engine.observe(db_session, scope, client, Scenario.REDIRECT)
        assert (
            result.event.failure == Failure.DESTINATION and len(requests) == 1 and len(calls) == 2
        )
