"""Windows/Linux real HTTP integration plus negative closed-contract tests."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.engines.web.client import ObservationFailed, _exchange
from app.engines.web.event_collector import collect
from app.engines.web.models import (
    Failure,
    ObservationRequest,
    ProtectionState,
    SafeResponse,
    Scenario,
    Scope,
)
from app.engines.web.policy_analyzer import analyze
from app.engines.web.response_parser import normalize
from app.engines.web.session_manager import SessionManager
from app.services.lab_policy import LabDenied, LabPolicy
from tests.web_fixtures import controlled_server, path


def scope():
    return Scope(user_id=uuid4(), environment_id=uuid4(), target_id=uuid4(), campaign_id=uuid4())


@pytest.mark.parametrize("field", ["url", "host", "headers", "password", "method", "proxy", "path"])
def test_contract_rejects_free_input(field):
    data = scope().model_dump(exclude={"user_id"})
    data.update(synthetic_client_id=uuid4(), **{field: "untrusted"})
    with pytest.raises(ValidationError):
        ObservationRequest.model_validate(data)


def test_parser_redacts_all_values_and_duplicate_ambiguity():
    body = json.dumps(
        {
            "password": "fixture-private",
            "email": "person@example.invalid",
            "token": "fixture-private",
            "nested": {"secret": "fixture-private"},
            "authenticated": "true",
            "protection_active": True,
        }
    ).encode()
    headers = [
        (b"content-type", b"application/json"),
        (b"set-cookie", b"private"),
        (b"authorization", b"Bearer private"),
        (b"retry-after", b"20"),
        (b"retry-after", b"30"),
        (b"ratelimit-remaining", b"person@example.invalid"),
    ]
    response = normalize(429, headers, body)
    serialized = response.model_dump_json()
    assert all(
        value not in serialized for value in ("fixture-private", "example.invalid", "Bearer")
    )
    assert response.authenticated is None and response.protection_signaled is True
    assert response.retry_after_seconds is None and response.rate_limit_remaining is None
    assert response.json_kind == "object" and response.session_cookie_observed


@pytest.mark.parametrize(
    "body,kind", [(b"[]", "array"), (b"42", "scalar"), (b"{", "invalid"), (b"\xff", "invalid")]
)
def test_parser_json_shape_only(body, kind):
    assert normalize(200, [(b"content-type", b"application/json")], body).json_kind == kind


@pytest.mark.parametrize(
    "value,expected",
    [(b"0", 0), (b"3600", 3600), (b"3601", None), (b"-1", None), (b"1e2", None), (b"1" * 40, None)],
)
def test_parser_numeric_header_bounds(value, expected):
    assert normalize(429, [(b"retry-after", value)], b"").retry_after_seconds == expected


@pytest.mark.parametrize(
    "scenario,status",
    [
        (Scenario.LANDING, 200),
        (Scenario.SESSION, 200),
        (Scenario.LIMITED, 429),
        (Scenario.SENSITIVE, 200),
    ],
)
async def test_real_http_bounded_observation(scenario, status):
    async with controlled_server() as (profile, policy, requests):
        session = SessionManager().create(scope(), profile)
        code, headers, body = await _exchange(profile, policy, path(scenario), session)
        assert code == status
        safe = normalize(code, headers, body)
        assert "fixture-private" not in safe.model_dump_json()
        assert len(requests) == 1 and requests[0].startswith(b"GET ")
        assert b"Authorization:" not in requests[0] and b"X-Forwarded-For:" not in requests[0]


@pytest.mark.parametrize(
    "scenario,reason", [(Scenario.SLOW, Failure.TIMEOUT), (Scenario.LARGE, Failure.TOO_LARGE)]
)
async def test_real_timeout_and_giant_response(scenario, reason):
    async with controlled_server() as (profile, policy, _):
        with pytest.raises(ObservationFailed) as error:
            await _exchange(
                profile, policy, path(scenario), SessionManager().create(scope(), profile)
            )
        assert error.value.reason == reason


@pytest.mark.parametrize(
    "raw",
    [
        b"HTTP/1.1 200 OK\r\nContent-Encoding: gzip\r\nContent-Length: 0\r\n\r\n",
        b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nx",
        b"HTTP/1.1 101 Switching Protocols\r\nConnection: upgrade\r\nUpgrade: test\r\n\r\n",
        b"invalid\r\n\r\n",
    ],
)
async def test_real_malformed_compressed_or_incomplete_response_fails_closed(raw):
    async with controlled_server(raw=raw) as (profile, policy, _):
        with pytest.raises(ObservationFailed):
            await _exchange(profile, policy, "/", SessionManager().create(scope(), profile))


async def test_real_chunked_framing_and_body_limit():
    raw = b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2\r\n{}\r\n0\r\n\r\n"
    async with controlled_server(raw=raw) as (profile, policy, _):
        assert (await _exchange(profile, policy, "/", SessionManager().create(scope(), profile)))[
            2
        ] == b"{}"


async def test_session_isolation_expiry_revocation_and_cookie_controls():
    async with controlled_server() as (profile, _, _):
        owner = scope()
        manager = SessionManager(max_sessions=2)
        first, second = manager.create(owner, profile), manager.create(owner, profile)
        first.receive(
            [
                (b"set-cookie", b"session=private; Path=/; Max-Age=60"),
                (b"set-cookie", b"other=private; Domain=outside.invalid"),
                (b"set-cookie", b"secure_session=private; Secure; Path=/"),
                (b"set-cookie", b"bad=private\r\nInjected: true"),
                (b"set-cookie", b"expires=private; Expires=tomorrow"),
            ]
        )
        assert first.header("/", False) == b"session=private"
        assert second.header("/", False) is None
        assert b"secure_session=" in first.header("/", True)
        with pytest.raises(LabDenied):
            manager.get(first.id, scope(), profile)
        with pytest.raises(LabDenied):
            manager.create(owner, profile)
        first.receive([(b"set-cookie", b"session=private; Max-Age=0")])
        assert first.header("/", False) is None
        manager.revoke(first.id, owner)
        assert not first.cookies
        with pytest.raises(LabDenied):
            manager.get(first.id, owner, profile)
        second.deadline = 0
        with pytest.raises(LabDenied):
            second.header("/", False)
        manager.close()


async def test_session_expires_during_response_and_cancellation_closes_connection():
    async with controlled_server(delay=0.03) as (profile, policy, _):
        session = SessionManager(ttl_seconds=0.01).create(scope(), profile)
        await _exchange(profile, policy, "/", session)
        with pytest.raises(LabDenied):
            session.receive([])
    async with controlled_server(delay=1) as (profile, policy, requests):
        task = asyncio.create_task(
            _exchange(profile, policy, "/", SessionManager().create(scope(), profile))
        )
        await asyncio.sleep(0.02)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert requests


def event(scenario=Scenario.LANDING, status=200, **changes):
    response = SafeResponse(
        status=status, received_bytes=0, media_type="json", json_kind="object", **changes
    )
    return collect(scope(), uuid4(), scenario, response=response)


def correlated(*events):
    first = events[0]
    return tuple(
        e.model_copy(
            update={
                "campaign_id": first.campaign_id,
                "event_id": uuid4(),
                "environment_id": first.environment_id,
                "target_id": first.target_id,
                "synthetic_client_id": first.synthetic_client_id,
                "timestamp": first.timestamp + timedelta(seconds=i * 2),
            }
        )
        for i, e in enumerate(events)
    )


def test_classifier_all_states_and_429_false_positive():
    assert analyze(()).state == ProtectionState.INCONCLUSIVE
    assert analyze((event(status=429),)).state == ProtectionState.INCONCLUSIVE
    assert analyze((event(),)).state == ProtectionState.PROTECTION_NOT_OBSERVED
    blocked = event(
        Scenario.LIMITED,
        429,
        retry_after_seconds=2,
        rate_limit_remaining=0,
        protection_signaled=True,
        authenticated=False,
    )
    assert analyze((blocked,)).state == ProtectionState.PROTECTION_OBSERVED
    control = event(Scenario.CONTROL)
    result = analyze(correlated(control, blocked, blocked, control))
    assert result.state == ProtectionState.PROTECTION_EFFECTIVE_IN_TEST
    assert result.limitations and len(result.evidence_ids) == 4 and result.confidence < 1
    assert (
        analyze(correlated(control, blocked, blocked)).state == ProtectionState.PROTECTION_OBSERVED
    )
    allowed = event(Scenario.LIMITED, authenticated=True)
    assert (
        analyze(correlated(control, blocked, allowed)).state
        == ProtectionState.PROTECTION_INSUFFICIENT
    )
    assert analyze((control, blocked)).state == ProtectionState.INCONCLUSIVE  # different clients
    failed = blocked.model_copy(update={"response": None, "failure": Failure.TIMEOUT})
    assert analyze(correlated(control, blocked, failed)).state == ProtectionState.INCONCLUSIVE
    stale = blocked.model_copy(update={"timestamp": datetime.now(UTC) - timedelta(days=1)})
    assert analyze((blocked, stale)).state == ProtectionState.INCONCLUSIVE


def test_policy_defaults_disabled_and_invalid_bounds():
    assert not LabPolicy().web_enabled
    for changes in ({"web_min_interval_seconds": 0}, {"web_max_requests_per_environment": 101}):
        with pytest.raises(ValidationError):
            LabPolicy(**changes)
