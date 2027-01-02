"""Opt-in integration with the dedicated real OpenSSH and PostgreSQL laboratory."""

import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import asyncssh
import pytest
import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import database_connect_args
from app.engines.network.credential_store import MountedLabSecretStore
from app.engines.network.errors import AuthenticationFailed, NetworkAuditError
from app.engines.network.models import NetworkOperation, NetworkScope
from app.engines.network.ssh.adapter import SshAuditAdapter
from app.models import Base, Campaign, Environment
from app.services.lab_policy import load_policy
from app.services.network_audit import BackendNetworkAccess, execute_audit
from tests.test_web_dispatch import configure


@pytest_asyncio.fixture
async def openssh_installation():
    if os.environ.get("AUTHLAB_NETWORK_OPENSSH_TEST") != "1":
        pytest.skip("Requires the dedicated private OpenSSH/PostgreSQL integration installation")
    settings = get_settings()
    assert settings.environment == "test" and settings.database_url is not None
    url = settings.database_url.get_secret_value()
    assert url.endswith("/authlab_network_test") and url.startswith("postgresql+asyncpg://")
    policy = load_policy(settings.lab_policy_file)
    assert policy.enabled and policy.network_enabled
    profile = policy.profile("ssh-audit")
    assert profile.host == "ssh-audit" and profile.port == 2222 and profile.protocol == "ssh"
    store = MountedLabSecretStore(settings.network_secrets_dir)
    schema = "network_test_" + uuid4().hex
    options = database_connect_args(settings)
    admin = create_async_engine(url, connect_args=options)
    async with admin.begin() as connection:
        await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
    options["server_settings"] = {"search_path": schema}
    engine = create_async_engine(url, connect_args=options)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        yield async_sessionmaker(engine, expire_on_commit=False), policy, profile, store
    finally:
        await engine.dispose()
        async with admin.begin() as connection:
            await connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        await admin.dispose()


async def prepare(installation, *, volume=100):
    factory, policy, profile, store = installation
    policy = policy.model_copy(
        update={"profiles": {"controlled": profile}, "network_max_requests_per_environment": volume}
    )
    async with factory() as db:
        _, scope = await configure(db, profile, policy)
    return factory, policy, NetworkScope(**scope.model_dump()), store


async def test_real_openssh_effective_configuration_and_events(openssh_installation):
    factory, policy, scope, store = await prepare(openssh_installation)
    async with factory() as db:
        result = await execute_audit(db, policy, store, scope, NetworkOperation.CONFIGURATION)
        assert all(check.observed for check in result.checks)
        await asyncio.sleep(1.01)
        events = await execute_audit(db, policy, store, scope, NetworkOperation.EVENTS)
        assert events.events[0].count >= 1 and events.scanned_bytes > 0
        assert events.limitations and result.context.worker_id is None


async def test_real_openssh_expected_key_failure_without_retry(openssh_installation):
    factory, policy, scope, store = await prepare(openssh_installation)
    credentials = await store.load("synthetic-audit")
    key = asyncssh.generate_private_key("ssh-ed25519")
    with TemporaryDirectory(prefix="network-expected-denial-") as temporary:
        directory = Path(temporary)
        path = directory / "synthetic-audit.json"
        path.write_text(
            json.dumps(
                {
                    "private_key": key.export_private_key().decode(),
                    "host_public_key": credentials.host_public_key.get_secret_value(),
                }
            )
        )
        path.chmod(0o600)
        async with factory() as db:
            access = BackendNetworkAccess(db, policy)
            adapter = SshAuditAdapter(scope, access, MountedLabSecretStore(directory))
            try:
                with pytest.raises(AuthenticationFailed):
                    await adapter.inspect_configuration()
                with pytest.raises(AuthenticationFailed):
                    await adapter.collect_security_events()
            finally:
                await adapter.close()
            assert await db.scalar(select(Campaign.probe_count)) == 1
            assert await db.scalar(select(Environment.network_request_count)) == 1


async def test_real_postgres_network_rate_and_volume_across_instances(openssh_installation):
    factory, policy, scope, store = await prepare(openssh_installation, volume=2)

    async def once():
        async with factory() as db:
            try:
                return await execute_audit(db, policy, store, scope, NetworkOperation.CONFIGURATION)
            except NetworkAuditError:
                return None

    results = await asyncio.gather(*(once() for _ in range(6)))
    assert sum(result is not None for result in results) == 1
    await asyncio.sleep(1.01)
    assert await once() is not None
    await asyncio.sleep(1.01)
    assert await once() is None
    async with factory() as db:
        assert await db.scalar(select(Environment.network_request_count)) == 2
        assert await db.scalar(select(Campaign.probe_count)) == 2
