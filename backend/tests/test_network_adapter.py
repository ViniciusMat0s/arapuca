"""Actual SSH transport tests; no arbitrary destination or automated password attempt."""

import asyncio
import json
import logging
from dataclasses import replace

import asyncssh
import pytest
from pydantic import SecretStr, ValidationError

from app.engines.network.base import NetworkAuditAdapter
from app.engines.network.credential_store import MountedLabSecretStore
from app.engines.network.errors import (
    AuditTimeout,
    AuthenticationFailed,
    ErrorCode,
    HostKeyMismatch,
    InvalidEvidence,
    NetworkAuditError,
    ResponseLimitExceeded,
    ScopeDenied,
    SecretUnavailable,
)
from app.engines.network.models import AuditRequest, SshConfigurationSnapshot
from app.engines.network.registry import create_adapter
from app.engines.network.ssh.adapter import SshAuditAdapter
from app.engines.network.ssh.configuration_analyzer import analyze
from tests.network_fixtures import CONFIGURATION, controlled_ssh


async def test_real_ssh_preflight_configuration_events_and_close():
    async with controlled_ssh() as (access, secrets, state, _):
        adapter = create_adapter("ssh", access.grant.scope, access, secrets)
        validation = await adapter.validate_environment()
        assert validation.status == "preflight_validated" and state["connections"] == 0
        config = await adapter.inspect_configuration()
        assert all(check.observed for check in config.checks)
        events = await adapter.collect_security_events()
        assert events.events[0].count == 1 and events.scanned_bytes == 256
        assert config.context.correlation_id == events.context.correlation_id
        assert config.context.timestamp.utcoffset().total_seconds() == 0
        assert state["connections"] == access.reservations == 2
        assert state["commands"] == [
            "authlab-inspect-v1 configuration",
            "authlab-inspect-v1 events",
        ]
        assert config.context.worker_id is None and config.limitations
        await adapter.close()
        await adapter.close()
        with pytest.raises(NetworkAuditError) as error:
            await adapter.validate_environment()
        assert error.value.code == ErrorCode.CLOSED


async def test_expected_auth_failure_once_no_retry_on_same_instance():
    async with controlled_ssh(accept=False) as (access, secrets, state, _):
        adapter = SshAuditAdapter(access.grant.scope, access, secrets)
        with pytest.raises(AuthenticationFailed):
            await adapter.inspect_configuration()
        with pytest.raises(AuthenticationFailed):
            await adapter.collect_security_events()
        assert state["connections"] == state["public_key_checks"] == access.reservations == 1
        assert not state["commands"]
        await adapter.close()


async def test_host_key_mismatch_before_authentication():
    async with controlled_ssh() as (access, secrets, state, _):
        other = asyncssh.generate_private_key("ssh-ed25519").export_public_key().decode().strip()
        secrets.credentials = replace(secrets.credentials, host_public_key=SecretStr(other))
        adapter = SshAuditAdapter(access.grant.scope, access, secrets)
        with pytest.raises(HostKeyMismatch):
            await adapter.inspect_configuration()
        assert state["public_key_checks"] == 0 and not state["commands"]
        await adapter.close()


async def test_unapproved_target_fails_before_secret_load_or_connection():
    async with controlled_ssh() as (access, secrets, state, _):
        access.allowed = False
        adapter = SshAuditAdapter(access.grant.scope, access, secrets)
        with pytest.raises(ScopeDenied):
            await adapter.inspect_configuration()
        assert state["connections"] == secrets.loads == 0
        await adapter.close()


@pytest.mark.parametrize("change", ["private-key", "host-pin", "username"])
async def test_invalid_credential_configuration_fails_before_connection(change):
    async with controlled_ssh() as (access, secrets, state, _):
        if change == "private-key":
            secrets.credentials = replace(secrets.credentials, private_key=SecretStr("invalid"))
        elif change == "host-pin":
            secrets.credentials = replace(secrets.credentials, host_public_key=SecretStr("invalid"))
        else:
            secrets.credentials = replace(secrets.credentials, username="unapproved-account")
        adapter = SshAuditAdapter(access.grant.scope, access, secrets)
        with pytest.raises(SecretUnavailable):
            await adapter.validate_environment()
        assert state["connections"] == access.reservations == 0
        await adapter.close()


async def test_dns_change_is_denied_without_connecting(monkeypatch):
    async with controlled_ssh() as (access, secrets, state, _):

        async def changed_dns(profile):
            return profile.check_addresses({"169.254.169.254"})

        monkeypatch.setattr("app.engines.network.ssh.adapter.resolve_profile", changed_dns)
        adapter = SshAuditAdapter(access.grant.scope, access, secrets)
        with pytest.raises(ScopeDenied):
            await adapter.inspect_configuration()
        assert state["connections"] == 0 and access.reservations == 1
        await adapter.close()


async def test_close_while_dns_pending_prevents_connection(monkeypatch):
    async with controlled_ssh() as (access, secrets, state, _):
        from app.services.lab_policy import resolve_profile

        entered, resume = asyncio.Event(), asyncio.Event()

        async def delayed_dns(profile):
            entered.set()
            await resume.wait()
            return await resolve_profile(profile)

        monkeypatch.setattr("app.engines.network.ssh.adapter.resolve_profile", delayed_dns)
        adapter = SshAuditAdapter(access.grant.scope, access, secrets)
        task = asyncio.create_task(adapter.inspect_configuration())
        await asyncio.wait_for(entered.wait(), 1)
        await adapter.close()
        resume.set()
        with pytest.raises(NetworkAuditError) as error:
            await task
        assert error.value.code == ErrorCode.CLOSED and state["connections"] == 0


async def test_real_ssh_timeout_and_concurrent_use_denied():
    async with controlled_ssh(delay=1) as (access, secrets, state, started):
        access.grant = access.grant.model_copy(update={"timeout_seconds": 0.1})
        adapter = SshAuditAdapter(access.grant.scope, access, secrets)
        task = asyncio.create_task(adapter.inspect_configuration())
        await asyncio.wait_for(started.wait(), 2)
        with pytest.raises(NetworkAuditError) as error:
            await adapter.collect_security_events()
        assert error.value.code == ErrorCode.BUSY
        with pytest.raises(AuditTimeout):
            await task
        assert state["connections"] == 1
        await adapter.close()


@pytest.mark.parametrize(
    "response,stderr,reason",
    [
        (b"x" * 20000, b"", ResponseLimitExceeded),
        (b"{}", b"x" * 20000, ResponseLimitExceeded),
        (b"{", b"", InvalidEvidence),
        (b"{}", b"private target error", InvalidEvidence),
        (b'{"schema_version":1,"password":"fixture-private"}', b"", InvalidEvidence),
    ],
)
async def test_response_bounds_invalid_config_and_no_secret_logs(response, stderr, reason, caplog):
    caplog.set_level(logging.DEBUG)
    async with controlled_ssh(response=response, stderr=stderr) as (access, secrets, _, _):
        adapter = SshAuditAdapter(access.grant.scope, access, secrets)
        with pytest.raises(reason) as error:
            await adapter.inspect_configuration()
        assert "fixture-private" not in str(error.value) + caplog.text
        assert "private target error" not in caplog.text
        assert secrets.credentials.private_key.get_secret_value() not in caplog.text
        await adapter.close()


async def test_cancellation_and_external_close_release_real_connection():
    async with controlled_ssh(delay=1) as (access, secrets, _, started):
        adapter = SshAuditAdapter(access.grant.scope, access, secrets)
        task = asyncio.create_task(adapter.inspect_configuration())
        await asyncio.wait_for(started.wait(), 2)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert adapter._connection is None and adapter._socket is None
        await adapter.close()


def test_weak_configuration_not_reported_as_observed_protection():
    snapshot = SshConfigurationSnapshot(
        **{**CONFIGURATION, "password_authentication": True, "max_auth_tries": 5}
    )
    assert sum(not check.observed for check in analyze(snapshot)) == 2
    with pytest.raises(ValidationError):
        SshConfigurationSnapshot(**{**CONFIGURATION, "password_authentication": "false"})


@pytest.mark.parametrize(
    "extra",
    [
        "url",
        "host",
        "port",
        "username",
        "password",
        "command",
        "private_key",
        "secret_id",
        "protocol",
    ],
)
async def test_request_contract_and_future_protocols_rejected(extra):
    async with controlled_ssh() as (access, secrets, state, _):
        data = access.grant.scope.model_dump(exclude={"user_id"})
        with pytest.raises(ValidationError):
            AuditRequest(**data, operation="configuration", **{extra: "untrusted"})
        for protocol in ("ftp", "rdp", "arbitrary.module"):
            with pytest.raises(NetworkAuditError):
                create_adapter(protocol, access.grant.scope, access, secrets)
        assert state["connections"] == 0


async def test_mounted_secret_store_reference_permissions_bounds_and_redaction(tmp_path):
    store = MountedLabSecretStore(tmp_path)
    for reference in ("../outside", "invalid/ref", "", "A"):
        with pytest.raises(SecretUnavailable):
            await store.load(reference)
    path = tmp_path / "synthetic-audit.json"
    path.write_text(
        json.dumps({"private_key": "fixture-private", "host_public_key": "fixture-pin"})
    )
    path.chmod(0o600)
    credentials = await store.load("synthetic-audit")
    assert credentials.private_key.get_secret_value() == "fixture-private"
    assert "fixture-private" not in repr(credentials)
    path.write_text("x" * 16385)
    with pytest.raises(SecretUnavailable):
        await store.load("synthetic-audit")
    path.write_text('{"password":"fixture-private"}')
    with pytest.raises(SecretUnavailable):
        await store.load("synthetic-audit")


def test_interface_is_abstract():
    with pytest.raises(TypeError):
        NetworkAuditAdapter()
