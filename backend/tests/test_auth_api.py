"""Negative HTTP tests for authentication, session, CSRF, MFA, and RBAC boundaries."""

import asyncio
import smtplib
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import event, select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.main import create_app
from app.models import AuthSession, Environment, Role, User, UserRole
from app.services.authentication import (
    AuthenticationRateLimited,
    AuthenticationRejected,
    AuthenticationService,
    PasswordResetDeliveryUnavailable,
    digest,
)
from app.services.rate_limit import InMemoryRateLimiter
from app.services.reset_delivery import SmtpPasswordResetDelivery
from app.services.totp import decrypt_totp_secret, totp_for_step


class CapturingResetDelivery:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def send_reset(self, email: str, token: str) -> None:
        self.sent.append((email, token))


@pytest.fixture
def auth_system(tmp_path: Path):
    settings = Settings(
        environment="test",
        auth_encryption_key=SecretStr("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
        password_hash_memory_kib=8192,
        password_hash_time_cost=1,
    )
    application = create_app(settings)
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'auth.sqlite3'}", poolclass=NullPool
    )

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async def prepare_database() -> tuple[str, list[str]]:
        from app.models import Base

        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with factory() as session:
            service: AuthenticationService = application.state.auth_service
            return await service.bootstrap_initial_admin(
                session,
                email="admin@example.invalid",
                display_name="Lab administrator",
                password="synthetic admin password 7!",
            )

    factory = async_sessionmaker(engine, expire_on_commit=False)
    application.state.db_session_factory = factory
    service: AuthenticationService = application.state.auth_service
    delivery = CapturingResetDelivery()
    service.reset_delivery = delivery
    secret, recovery_codes = asyncio.run(prepare_database())
    with TestClient(application) as client:
        yield client, factory, service, delivery, secret, recovery_codes
    asyncio.run(engine.dispose())


def login(client: TestClient, password: str, mfa_code: str | None = None):
    body: dict[str, str] = {"email": "admin@example.invalid", "password": password}
    if mfa_code is not None:
        body["mfa_code"] = mfa_code
    return client.post("/api/auth/login", json=body, headers={"Origin": "http://testserver"})


def test_lab_registration_authorization_scope_and_revocation(auth_system, monkeypatch) -> None:
    from app.models import Campaign, Target
    from app.services.lab_policy import LabPolicy, TargetProfile
    from app.services.lab_transport import ProbeResult

    client, factory, _, _, secret, _ = auth_system
    client.app.state.lab_policy = LabPolicy(
        enabled=True,
        max_probes_per_campaign=1,
        profiles={
            "juice-shop": TargetProfile(
                host="juice-shop",
                protocol="http",
                port=3000,
                addresses=("10.253.91.10",),
                networks=("10.253.91.0/24",),
                enabled=True,
            )
        },
    )
    assert (
        client.post(
            "/api/admin/environments",
            json={"name": "synthetic"},
            headers={"Origin": "http://testserver"},
        ).status_code
        == 401
    )
    issued = login(
        client, "synthetic admin password 7!", totp_for_step(secret, int(time.time() // 30))
    )
    assert issued.status_code == 200
    client.headers.update(
        {"X-CSRF-Token": issued.json()["csrf_token"], "Origin": "http://testserver"}
    )
    assert (
        client.post(
            "/api/admin/environments",
            json={"name": "lab"},
            headers={"Origin": "http://evil.invalid"},
        ).status_code
        == 403
    )
    env = client.post("/api/admin/environments", json={"name": "synthetic"}).json()["id"]
    target_url = f"/api/admin/environments/{env}/targets"
    payload = {
        "profile_key": "juice-shop",
        "authorization_ref": "synthetic-approval",
        "enabled": True,
    }
    assert client.post(target_url, json=payload).status_code == 409
    assert (
        client.patch(f"/api/admin/environments/{env}", json={"status": "active"}).status_code == 200
    )
    assert client.post("/api/admin/environments", json={"name": "synthetic"}).status_code == 409
    assert (
        client.post(target_url, json=payload | {"url": "http://example.invalid"}).status_code == 422
    )
    assert client.post(target_url, json=payload | {"profile_key": "unapproved"}).status_code == 403
    registered = client.post(target_url, json=payload)
    assert registered.status_code == 201
    target = registered.json()["id"]
    assert client.post(target_url, json=payload).status_code == 409
    assert "host" not in registered.json()
    assert client.get(f"/api/environments/{env}/targets").json()[0]["id"] == target
    assert client.get(f"/api/environments/{env}/targets?limit=101").status_code == 422
    assert client.get(f"/api/environments/{uuid4()}/targets").status_code == 404

    async def prepare():
        async with factory() as db:
            row = await db.get(Target, UUID(target))
            environment = await db.get(Environment, UUID(env))
            campaign = Campaign(
                target_id=row.id,
                created_by_id=environment.owner_user_id,
                name="synthetic",
                status="queued",
            )
            db.add(campaign)
            await db.commit()
            return str(campaign.id)

    campaign_id = asyncio.run(prepare())
    ids = {"environment_id": env, "target_id": target, "campaign_id": campaign_id}
    assert client.post("/api/lab/probe", json=ids).status_code == 403
    approval_url = f"/api/admin/campaigns/{campaign_id}/target-authorization"
    assert client.put(approval_url, json={"enabled": True}).status_code == 200
    assert client.post("/api/lab/probe", json=ids | {"host": "example.invalid"}).status_code == 422

    async def synthetic_observation(*_args):
        return ProbeResult("http", 200, 16)

    monkeypatch.setattr("app.services.lab_targets.observe", synthetic_observation)
    assert client.post("/api/lab/probe", json=ids | {"target_id": str(uuid4())}).status_code == 403
    assert client.post("/api/lab/probe", json=ids).status_code == 200
    assert client.post("/api/lab/probe", json=ids).status_code == 403
    assert client.put(approval_url, json={"enabled": False}).status_code == 200
    assert client.post("/api/lab/probe", json=ids).status_code == 403
    assert client.patch(target_url + f"/{target}", json={"enabled": False}).status_code == 200
    assert client.put(approval_url, json={"enabled": True}).status_code == 403
    assert (
        client.patch(f"/api/admin/environments/{env}", json={"status": "disabled"}).status_code
        == 200
    )
    assert client.get(f"/api/environments/{env}/targets").status_code == 404

    assert (
        client.patch(f"/api/admin/environments/{env}", json={"status": "active"}).status_code == 200
    )
    asyncio.run(add_user(factory, auth_system[2], "researcher-lab@example.invalid", "researcher"))
    other = client.post(
        "/api/auth/login",
        json={"email": "researcher-lab@example.invalid", "password": "synthetic user password 4!"},
    )
    assert other.status_code == 200
    client.headers["X-CSRF-Token"] = other.json()["csrf_token"]
    assert client.post("/api/admin/environments", json={"name": "unauthorized"}).status_code == 403
    assert client.get(f"/api/environments/{env}/targets").status_code == 404


async def add_user(
    factory: async_sessionmaker, service: AuthenticationService, email: str, role_key: str
) -> str:
    async with factory() as session:
        user = User(
            email_normalized=email,
            display_name="Synthetic test identity",
            password_hash=service.passwords.hash("synthetic user password 4!"),
        )
        role = await session.scalar(select(Role).where(Role.role_key == role_key))
        assert role is not None
        session.add(user)
        await session.flush()
        session.add(UserRole(user_id=user.id, role_id=role.id))
        await session.commit()
        return str(user.id)


def test_no_session_login_mfa_and_session_cookie_safety(auth_system) -> None:
    client, _, _, _, secret, _ = auth_system
    assert client.get("/api/auth/me").status_code == 401
    invalid = login(client, "synthetic admin password 7!", "abcdef")
    assert invalid.status_code == 401
    step = int(time.time() // 30)
    response = login(client, "synthetic admin password 7!", totp_for_step(secret, step))
    assert response.status_code == 200
    assert "session" not in response.json()
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/api/auth/me").json()["roles"] == ["administrator"]


def test_session_cookie_stores_only_hash_and_is_secure_over_https(auth_system) -> None:
    client, factory, service, _, secret, _ = auth_system
    https_client = TestClient(client.app, base_url="https://testserver")
    response = https_client.post(
        "/api/auth/login",
        json={
            "email": "admin@example.invalid",
            "password": "synthetic admin password 7!",
            "mfa_code": totp_for_step(secret, int(time.time() // 30)),
        },
        headers={"Origin": "https://testserver"},
    )
    assert response.status_code == 200
    cookie_header = response.headers["set-cookie"].lower()
    assert "secure" in cookie_header and "httponly" in cookie_header
    raw_cookie = https_client.cookies.get(service.settings.session_cookie_name)
    assert raw_cookie

    async def stored_digest() -> str | None:
        async with factory() as session:
            return await session.scalar(
                select(AuthSession.token_hash).where(AuthSession.token_hash == digest(raw_cookie))
            )

    assert asyncio.run(stored_digest()) == digest(raw_cookie)
    assert raw_cookie != digest(raw_cookie)


def test_csrf_required_logout_revokes_session(auth_system) -> None:
    client, _, _, _, secret, _ = auth_system
    step = int(time.time() // 30)
    response = login(client, "synthetic admin password 7!", totp_for_step(secret, step))
    csrf = response.json()["csrf_token"]
    assert client.post("/api/auth/logout").status_code == 401
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": "invalid"}).status_code == 401
    logout = client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logout.status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_csrf_refresh_requires_same_origin_and_rotates_token(auth_system) -> None:
    client, _, _, _, secret, _ = auth_system
    step = int(time.time() // 30)
    authenticated = login(client, "synthetic admin password 7!", totp_for_step(secret, step))
    old_csrf = authenticated.json()["csrf_token"]

    assert client.post("/api/auth/session/csrf").status_code == 403
    refreshed = client.post("/api/auth/session/csrf", headers={"Origin": "http://testserver"})
    assert refreshed.status_code == 200
    assert refreshed.headers["cache-control"] == "no-store"
    new_csrf = refreshed.json()["csrf_token"]
    assert new_csrf != old_csrf
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": old_csrf}).status_code == 401
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": new_csrf}).status_code == 204


def test_csrf_refresh_rejects_missing_session(auth_system) -> None:
    client, *_ = auth_system
    response = client.post("/api/auth/session/csrf", headers={"Origin": "http://testserver"})
    assert response.status_code == 401


def test_csrf_refresh_rejects_cross_origin(auth_system) -> None:
    client, *_ = auth_system
    response = client.post(
        "/api/auth/session/csrf", headers={"Origin": "https://untrusted.invalid"}
    )
    assert response.status_code == 403


def test_csrf_rotation_rejects_a_session_revoked_during_rotation(auth_system) -> None:
    client, factory, service, _, secret, _ = auth_system
    authenticated = login(
        client,
        "synthetic admin password 7!",
        totp_for_step(secret, int(time.time() // 30)),
    )
    raw_cookie = client.cookies.get(service.settings.session_cookie_name)
    csrf = authenticated.json()["csrf_token"]
    assert raw_cookie

    async def revoke_and_rotate() -> None:
        async with factory() as session:
            identity = await service.authenticate_session(session, raw_cookie, csrf, "GET")
            await service.logout(session, identity)
            with pytest.raises(AuthenticationRejected):
                await service.rotate_csrf_token(session, identity)

    asyncio.run(revoke_and_rotate())


def test_absolute_expiry_and_revocation_are_enforced(auth_system) -> None:
    client, factory, service, _, secret, _ = auth_system
    response = login(
        client,
        "synthetic admin password 7!",
        totp_for_step(secret, int(time.time() // 30)),
    )
    raw_cookie = client.cookies.get(service.settings.session_cookie_name)
    assert raw_cookie

    async def expire() -> None:
        async with factory() as session:
            await session.execute(
                update(AuthSession)
                .where(AuthSession.token_hash == digest(raw_cookie))
                .values(expires_at=datetime(2000, 1, 1, tzinfo=UTC))
            )
            await session.commit()

    asyncio.run(expire())
    assert client.get("/api/auth/me").status_code == 401
    assert response.status_code == 200


def test_idle_expiration_is_enforced(auth_system) -> None:
    client, factory, service, _, secret, _ = auth_system
    login(client, "synthetic admin password 7!", totp_for_step(secret, int(time.time() // 30)))
    raw_cookie = client.cookies.get(service.settings.session_cookie_name)

    async def expire_idle() -> None:
        async with factory() as session:
            await session.execute(
                update(AuthSession)
                .where(AuthSession.token_hash == digest(raw_cookie))
                .values(last_seen_at=datetime(2000, 1, 1, tzinfo=UTC))
            )
            await session.commit()

    asyncio.run(expire_idle())
    assert client.get("/api/auth/me").status_code == 401


def test_recovery_code_is_one_time_and_totp_is_not_replayable(auth_system) -> None:
    client, factory, service, _, secret, recovery_codes = auth_system
    recovery = recovery_codes[0]
    first = login(client, "synthetic admin password 7!", recovery)
    assert first.status_code == 200
    old_cookie = client.cookies.get(service.settings.session_cookie_name)
    assert old_cookie
    replacement = login(client, "synthetic admin password 7!", recovery_codes[1])
    assert replacement.status_code == 200

    async def old_session_revoked() -> bool:
        async with factory() as session:
            old_session = await session.scalar(
                select(AuthSession).where(AuthSession.token_hash == digest(old_cookie))
            )
            return old_session is not None and old_session.revoked_at is not None

    assert asyncio.run(old_session_revoked())
    client.post("/api/auth/logout", headers={"X-CSRF-Token": replacement.json()["csrf_token"]})
    assert login(client, "synthetic admin password 7!", recovery).status_code == 401

    code = totp_for_step(secret, int(time.time() // 30))
    second = login(client, "synthetic admin password 7!", code)
    assert second.status_code == 200
    client.post("/api/auth/logout", headers={"X-CSRF-Token": second.json()["csrf_token"]})
    assert login(client, "synthetic admin password 7!", code).status_code == 401


def test_password_recovery_is_generic_and_single_use(auth_system) -> None:
    client, _, _, delivery, secret, _ = auth_system
    headers = {"Origin": "http://testserver"}
    known = client.post(
        "/api/auth/password-reset/request",
        json={"email": "admin@example.invalid"},
        headers=headers,
    )
    unknown = client.post(
        "/api/auth/password-reset/request",
        json={"email": "nobody@example.invalid"},
        headers=headers,
    )
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    token = delivery.sent[0][1]
    reset = client.post(
        "/api/auth/password-reset/complete",
        json={"token": token, "new_password": "new synthetic password 8!"},
        headers=headers,
    )
    assert reset.status_code == 204
    replay = client.post(
        "/api/auth/password-reset/complete",
        json={"token": token, "new_password": "another synthetic password 9!"},
        headers=headers,
    )
    assert replay.status_code == 400
    assert (
        login(
            client,
            "new synthetic password 8!",
            totp_for_step(secret, int(time.time() // 30)),
        ).status_code
        == 200
    )
    assert login(client, "synthetic admin password 7!", "abcdef").status_code == 401


def test_idor_and_client_role_elevation_are_denied(auth_system) -> None:
    client, factory, service, _, _, _ = auth_system

    async def add_researcher_and_environments() -> tuple[str, str, str]:
        async with factory() as session:
            researcher = User(
                email_normalized="researcher@example.invalid",
                display_name="Synthetic researcher",
                password_hash=service.passwords.hash("synthetic researcher password 2!"),
            )
            session.add(researcher)
            await session.flush()
            role = await session.scalar(select(Role).where(Role.role_key == "researcher"))
            assert role is not None
            session.add(UserRole(user_id=researcher.id, role_id=role.id))
            environment = Environment(owner_user_id=researcher.id, name="private-lab")
            admin = await session.scalar(
                select(User).where(User.email_normalized == "admin@example.invalid")
            )
            assert admin is not None
            other_environment = Environment(owner_user_id=admin.id, name="admin-private-lab")
            session.add_all([environment, other_environment])
            await session.commit()
            return str(researcher.id), str(environment.id), str(other_environment.id)

    researcher_id, environment_id, other_environment_id = asyncio.run(
        add_researcher_and_environments()
    )
    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "researcher@example.invalid",
            "password": "synthetic researcher password 2!",
            "roles": ["administrator"],
        },
        headers={"Origin": "http://testserver"},
    )
    assert login_response.status_code == 200
    assert login_response.json()["user"]["roles"] == ["researcher"]
    assert client.get(f"/api/environments/{environment_id}").status_code == 200
    assert client.get(f"/api/environments/{other_environment_id}").status_code == 404
    denied_role_change = client.put(
        f"/api/admin/users/{researcher_id}/roles",
        json={"roles": ["administrator"]},
        headers={"X-CSRF-Token": login_response.json()["csrf_token"]},
    )
    assert denied_role_change.status_code == 403
    assert researcher_id != environment_id


def test_role_management_requires_authentication(auth_system) -> None:
    client, _, _, _, _, _ = auth_system
    # A caller cannot provide role claims as a substitute for a persisted RBAC grant.
    response = client.put(
        f"/api/admin/users/{uuid4()}/roles",
        json={"roles": ["administrator"]},
        headers={"Origin": "http://testserver"},
    )
    assert response.status_code == 401


def test_admin_invites_users_and_role_changes_revoke_their_sessions(auth_system) -> None:
    client, _, _, delivery, secret, _ = auth_system
    admin_login = login(
        client,
        "synthetic admin password 7!",
        totp_for_step(secret, int(time.time() // 30)),
    )
    csrf = admin_login.json()["csrf_token"]
    invited = client.post(
        "/api/admin/users",
        json={
            "email": "new-researcher@example.invalid",
            "display_name": "New researcher",
            "roles": ["researcher"],
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert invited.status_code == 201
    assert "token" not in invited.text.lower()
    invite_token = delivery.sent[-1][1]
    assert (
        client.post(
            "/api/auth/password-reset/complete",
            json={"token": invite_token, "new_password": "invited researcher password 5!"},
            headers={"Origin": "http://testserver"},
        ).status_code
        == 204
    )
    researcher_client = TestClient(client.app)
    researcher_login = researcher_client.post(
        "/api/auth/login",
        json={
            "email": "new-researcher@example.invalid",
            "password": "invited researcher password 5!",
        },
        headers={"Origin": "http://testserver"},
    )
    assert researcher_login.status_code == 200
    assert researcher_client.cookies.get("authlab_session")

    user_id = invited.json()["user_id"]
    blocked_promotion = client.put(
        f"/api/admin/users/{user_id}/roles",
        json={"roles": ["administrator"]},
        headers={"X-CSRF-Token": csrf},
    )
    assert blocked_promotion.status_code == 400
    updated = client.put(
        f"/api/admin/users/{user_id}/roles",
        json={"roles": ["analyst"]},
        headers={"X-CSRF-Token": csrf},
    )
    assert updated.status_code == 200
    assert updated.json()["roles"] == ["analyst"]
    assert researcher_client.get("/api/auth/me").status_code == 401


def test_mfa_enrollment_requires_valid_totp_and_rotates_session(auth_system) -> None:
    client, factory, service, _, _, _ = auth_system
    asyncio.run(add_user(factory, service, "mfa-user@example.invalid", "researcher"))
    user_login = client.post(
        "/api/auth/login",
        json={"email": "mfa-user@example.invalid", "password": "synthetic user password 4!"},
        headers={"Origin": "http://testserver"},
    )
    assert user_login.status_code == 200
    enrollment = client.post(
        "/api/auth/mfa/enroll", headers={"X-CSRF-Token": user_login.json()["csrf_token"]}
    )
    assert enrollment.status_code == 200
    secret = enrollment.json()["secret"]
    invalid = client.post(
        "/api/auth/mfa/enable",
        json={"code": "abcdef"},
        headers={"X-CSRF-Token": user_login.json()["csrf_token"]},
    )
    assert invalid.status_code == 400
    enabled = client.post(
        "/api/auth/mfa/enable",
        json={"code": totp_for_step(secret, int(time.time() // 30))},
        headers={"X-CSRF-Token": user_login.json()["csrf_token"]},
    )
    assert enabled.status_code == 200
    assert len(enabled.json()["recovery_codes"]) == 10
    assert enabled.json()["csrf_token"] != user_login.json()["csrf_token"]


def test_non_admin_can_disable_mfa_with_one_use_code_and_session_rotation(auth_system) -> None:
    client, factory, service, _, _, _ = auth_system
    asyncio.run(add_user(factory, service, "mfa-disable@example.invalid", "researcher"))
    logged_in = client.post(
        "/api/auth/login",
        json={"email": "mfa-disable@example.invalid", "password": "synthetic user password 4!"},
        headers={"Origin": "http://testserver"},
    )
    enrollment = client.post(
        "/api/auth/mfa/enroll", headers={"X-CSRF-Token": logged_in.json()["csrf_token"]}
    )
    enabled = client.post(
        "/api/auth/mfa/enable",
        json={"code": totp_for_step(enrollment.json()["secret"], int(time.time() // 30))},
        headers={"X-CSRF-Token": logged_in.json()["csrf_token"]},
    )
    disabled = client.post(
        "/api/auth/mfa/disable",
        json={"code": enabled.json()["recovery_codes"][0]},
        headers={"X-CSRF-Token": enabled.json()["csrf_token"]},
    )
    assert disabled.status_code == 204
    assert "set-cookie" in disabled.headers
    assert client.get("/api/auth/me").status_code == 200


def test_administrator_cannot_disable_required_mfa(auth_system) -> None:
    client, _, _, _, secret, _ = auth_system
    response = login(
        client, "synthetic admin password 7!", totp_for_step(secret, int(time.time() // 30))
    )
    denied = client.post(
        "/api/auth/mfa/disable",
        json={"code": totp_for_step(secret, int(time.time() // 30))},
        headers={"X-CSRF-Token": response.json()["csrf_token"]},
    )
    assert denied.status_code == 403


def test_bootstrap_is_one_time_and_totp_secret_is_encrypted(auth_system) -> None:
    _, factory, service, _, secret, _ = auth_system

    async def inspect_and_replay() -> None:
        async with factory() as session:
            user = await session.scalar(
                select(User).where(User.email_normalized == "admin@example.invalid")
            )
            assert user is not None
            from app.models import TotpCredential

            credential = await session.get(TotpCredential, user.id)
            assert credential is not None
            assert secret.encode("ascii") not in credential.encrypted_secret
            assert decrypt_totp_secret(service.settings, credential.encrypted_secret) == secret
        async with factory() as session:
            with pytest.raises(AuthenticationRejected):
                await service.bootstrap_initial_admin(
                    session,
                    email="another@example.invalid",
                    display_name="Another administrator",
                    password="synthetic another password 8!",
                )

    asyncio.run(inspect_and_replay())


def test_rate_limit_and_argon2id_password_helpers(auth_system) -> None:
    _, factory, service, _, _, _ = auth_system
    password_service = service.passwords
    encoded = password_service.hash("long synthetic passphrase 8!")
    assert encoded.startswith("$argon2id$")
    assert password_service.verify("long synthetic passphrase 8!", encoded)
    assert not password_service.verify("wrong synthetic passphrase", encoded)
    assert not password_service.verify("anything", "invalid-hash")
    assert not password_service.needs_rehash("invalid-hash")
    password_service.validate_password("valid synthetic password 8!")
    with pytest.raises(ValueError):
        password_service.validate_password("short")

    async def exercise_limiter() -> tuple[bool, bool]:
        limiter = InMemoryRateLimiter()
        first = await limiter.allow("test", "synthetic-user", 1, 60)
        second = await limiter.allow("test", "synthetic-user", 1, 60)
        return first, second

    assert asyncio.run(exercise_limiter()) == (True, False)

    async def exercise_auth_limit() -> None:
        service.settings.login_rate_limit_count = 1
        async with factory() as session:
            with pytest.raises(AuthenticationRejected):
                await service.login(
                    session,
                    email="unknown@example.invalid",
                    password="synthetic password 1!",
                    mfa_code=None,
                    client_host="127.0.0.1",
                )
        async with factory() as session:
            with pytest.raises(AuthenticationRateLimited):
                await service.login(
                    session,
                    email="unknown@example.invalid",
                    password="synthetic password 1!",
                    mfa_code=None,
                    client_host="127.0.0.1",
                )

    asyncio.run(exercise_auth_limit())


def test_password_reset_rate_limit_is_fail_closed_and_generic(auth_system) -> None:
    client, _, service, _, _, _ = auth_system
    service.settings.recovery_rate_limit_count = 1
    headers = {"Origin": "http://testserver"}
    first = client.post(
        "/api/auth/password-reset/request",
        json={"email": "nobody@example.invalid"},
        headers=headers,
    )
    second = client.post(
        "/api/auth/password-reset/request",
        json={"email": "nobody@example.invalid"},
        headers=headers,
    )
    assert first.status_code == second.status_code == 202
    assert first.json() == second.json()


def test_smtp_reset_delivery_uses_tls_and_puts_token_in_fragment(monkeypatch) -> None:
    settings = Settings(
        environment="test",
        smtp_host="mail.example.invalid",
        smtp_from_address="authlab@example.invalid",
        password_reset_public_url="https://app.example.invalid/recover",
    )
    observations: dict[str, str] = {}

    class FakeSmtp:
        def __init__(self, host: str, port: int, timeout: float) -> None:
            observations["host"] = host
            observations["port"] = str(port)
            observations["timeout"] = str(timeout)

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> None:
            return None

        def ehlo(self) -> None:
            return None

        def starttls(self, context) -> None:
            observations["tls"] = "yes" if context is not None else "no"

        def send_message(self, message) -> None:
            observations["body"] = message.get_content()

    monkeypatch.setattr(smtplib, "SMTP", FakeSmtp)
    asyncio.run(
        SmtpPasswordResetDelivery(settings).send_reset("user@example.invalid", "synthetic-token")
    )
    assert observations["tls"] == "yes"
    assert "#token=synthetic-token" in observations["body"]


def test_cross_origin_login_and_password_recovery_are_rejected(auth_system) -> None:
    client, _, _, _, _, _ = auth_system
    login_response = client.post(
        "/api/auth/login",
        json={"email": "admin@example.invalid", "password": "irrelevant password"},
        headers={"Origin": "https://attacker.example"},
    )
    reset_response = client.post(
        "/api/auth/password-reset/request",
        json={"email": "admin@example.invalid"},
        headers={"Origin": "https://attacker.example"},
    )
    assert login_response.status_code == reset_response.status_code == 403


def test_password_policy_and_role_transitions_fail_closed(auth_system) -> None:
    client, factory, service, _, secret, _ = auth_system
    admin_login = login(
        client,
        "synthetic admin password 7!",
        totp_for_step(secret, int(time.time() // 30)),
    )
    raw_cookie = client.cookies.get(service.settings.session_cookie_name)
    assert raw_cookie

    async def exercise() -> None:
        async with factory() as session:
            admin_identity = await service.authenticate_session(session, raw_cookie, None, "GET")
            assert await service.has_permission(session, admin_identity, "users:manage")
            assert not await service.has_permission(session, admin_identity, "unknown:permission")
            researcher_id = UUID(
                await add_user(factory, service, "role-target@example.invalid", "researcher")
            )
            with pytest.raises(AuthenticationRejected):
                await service.assign_roles(session, admin_identity, uuid4(), ["analyst"])
            with pytest.raises(AuthenticationRejected):
                await service.assign_roles(
                    session, admin_identity, researcher_id, ["administrator"]
                )
            with pytest.raises(AuthenticationRejected):
                await service.assign_roles(session, admin_identity, researcher_id, ["unknown"])
            changed, revoked, replacement = await service.assign_roles(
                session, admin_identity, researcher_id, ["analyst"]
            )
            assert changed == ("analyst",) and revoked == 0 and replacement is None
            with pytest.raises(AuthenticationRejected):
                await service.assign_roles(
                    session, admin_identity, admin_identity.user_id, ["analyst"]
                )

    assert admin_login.status_code == 200
    asyncio.run(exercise())
    with pytest.raises(ValueError):
        service.validate_password("x" * 1025)
    with pytest.raises(ValueError):
        service.validate_password("too short")


def test_invitation_and_recovery_delivery_fail_closed(auth_system) -> None:
    client, factory, service, delivery, secret, _ = auth_system
    response = login(
        client,
        "synthetic admin password 7!",
        totp_for_step(secret, int(time.time() // 30)),
    )
    raw_cookie = client.cookies.get(service.settings.session_cookie_name)
    assert raw_cookie

    class FailingDelivery:
        async def send_reset(self, email: str, token: str) -> None:
            raise OSError("synthetic delivery failure")

    async def exercise() -> None:
        async with factory() as session:
            identity = await service.authenticate_session(session, raw_cookie, None, "GET")
            with pytest.raises(PasswordResetDeliveryUnavailable):
                await service.invite_user(
                    session,
                    identity,
                    email="bad-role@example.invalid",
                    display_name="Bad role",
                    role_keys=["administrator"],
                )
            with pytest.raises(AuthenticationRejected):
                await service.invite_user(
                    session,
                    identity,
                    email="admin@example.invalid",
                    display_name="Duplicate",
                    role_keys=["analyst"],
                )
            service.reset_delivery = FailingDelivery()
            with pytest.raises(PasswordResetDeliveryUnavailable):
                await service.invite_user(
                    session,
                    identity,
                    email="delivery-failure@example.invalid",
                    display_name="Delivery failure",
                    role_keys=["analyst"],
                )
        async with factory() as session:
            with pytest.raises(AuthenticationRejected):
                await service.complete_password_reset(
                    session,
                    token="invalid-token",
                    new_password="valid synthetic password 8!",
                    client_host="127.0.0.1",
                )
            job = await service.begin_password_reset(
                session, email="admin@example.invalid", client_host="127.0.0.2"
            )
        assert job is not None
        await service.deliver_password_reset(factory, email=job[0], token=job[1])
        async with factory() as session:
            with pytest.raises(AuthenticationRejected):
                await service.complete_password_reset(
                    session,
                    token=job[1],
                    new_password="valid synthetic password 9!",
                    client_host="127.0.0.3",
                )

    assert response.status_code == 200
    asyncio.run(exercise())
    assert delivery.sent == []


def test_invitation_endpoint_and_self_role_change_rotate_session(auth_system) -> None:
    client, _, service, _, secret, _ = auth_system
    response = login(
        client,
        "synthetic admin password 7!",
        totp_for_step(secret, int(time.time() // 30)),
    )
    csrf = response.json()["csrf_token"]
    admin_id = response.json()["user"]["id"]
    service.reset_delivery = None
    denied = client.post(
        "/api/admin/users",
        json={"email": "blocked@example.invalid", "display_name": "Blocked", "roles": ["analyst"]},
        headers={"X-CSRF-Token": csrf},
    )
    assert denied.status_code == 503
    invalid_roles = client.post(
        "/api/admin/users",
        json={"email": "blocked@example.invalid", "display_name": "Blocked", "roles": ["unknown"]},
        headers={"X-CSRF-Token": csrf},
    )
    assert invalid_roles.status_code == 422
    rotated = client.put(
        f"/api/admin/users/{admin_id}/roles",
        json={"roles": ["administrator"]},
        headers={"X-CSRF-Token": csrf},
    )
    assert rotated.status_code == 200
    assert rotated.json()["csrf_token"]
    assert client.get("/api/auth/me").status_code == 200
