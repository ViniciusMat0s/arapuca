"""Opt-in real PostgreSQL integration, restricted to a dedicated test database."""

import asyncio
import os
from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import database_connect_args
from app.engines.web.client import WebEngine
from app.engines.web.models import ProtectionState, Scenario
from app.models import Base, Campaign, Environment
from app.services.lab_policy import LabDenied
from tests.test_web_dispatch import configure
from tests.web_fixtures import controlled_server


@pytest_asyncio.fixture
async def postgres_factory():
    if os.environ.get("AUTHLAB_WEB_POSTGRES_TEST") != "1":
        pytest.skip("Requires the dedicated private Web Engine PostgreSQL test installation")
    settings = get_settings()
    assert settings.environment == "test" and settings.database_url is not None
    url = settings.database_url.get_secret_value()
    assert url.endswith("/authlab_web_test") and url.startswith("postgresql+asyncpg://")
    schema = "web_test_" + uuid4().hex
    options = database_connect_args(settings)
    engine = create_async_engine(url, connect_args=options)
    async with engine.begin() as connection:
        await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    options["server_settings"] = {"search_path": schema}
    scoped = create_async_engine(url, connect_args=options)
    try:
        async with scoped.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        yield async_sessionmaker(scoped, expire_on_commit=False)
    finally:
        await scoped.dispose()
        async with engine.begin() as connection:
            await connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        await engine.dispose()


async def test_postgres_atomic_rate_across_instances_and_volume(postgres_factory):
    async with controlled_server() as (profile, policy, requests):
        policy = policy.model_copy(update={"web_max_requests_per_environment": 2})
        async with postgres_factory() as db:
            _, scope = await configure(db, profile, policy)

        async def request_once():
            async with postgres_factory() as db:
                engine = WebEngine(policy)
                client = await engine.create_session(db, scope)
                try:
                    return await engine.observe(db, scope, client, Scenario.LANDING)
                except LabDenied:
                    return None
                finally:
                    await engine.aclose()

        results = await asyncio.gather(*(request_once() for _ in range(6)))
        assert sum(result is not None for result in results) == len(requests) == 1
        await asyncio.sleep(1.01)
        assert await request_once() is not None
        assert len(requests) == 2
        await asyncio.sleep(1.01)
        assert await request_once() is None
        async with postgres_factory() as db:
            assert await db.scalar(select(Environment.web_request_count)) == 2
            assert await db.scalar(select(Campaign.probe_count)) == 2


async def test_postgres_real_correlated_fixture_classification(postgres_factory):
    async with controlled_server() as (profile, policy, _):
        async with postgres_factory() as db:
            engine, scope = await configure(db, profile, policy)
            client = await engine.create_session(db, scope)
            result = None
            for index, scenario in enumerate(
                (Scenario.CONTROL, Scenario.LIMITED, Scenario.LIMITED, Scenario.CONTROL)
            ):
                if index:
                    await asyncio.sleep(1.01)
                result = await engine.observe(db, scope, client, scenario)
            assert result.analysis.state == ProtectionState.PROTECTION_EFFECTIVE_IN_TEST
            assert len(result.analysis.evidence_ids) == 4 and result.analysis.limitations
            await engine.aclose()
