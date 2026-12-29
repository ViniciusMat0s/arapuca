from uuid import uuid4

import pytest
import pytest_asyncio
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models import (
    Base,
    Campaign,
    Environment,
    Permission,
    Role,
    RolePermission,
    Target,
    User,
    UserRole,
)
from app.repositories.scoped import ScopedRepository
from app.services.environment_access import EnvironmentAccessDenied, EnvironmentAccessService
from app.services.transactions import transaction


@pytest_asyncio.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


async def create_owner(session):
    user = User(
        email_normalized="lab@example.invalid",
        password_hash="$argon2id$synthetic",
        display_name="Lab owner",
    )
    session.add(user)
    await session.flush()
    environment = Environment(owner_user_id=user.id, name="isolated-lab")
    session.add(environment)
    await session.flush()
    return user, environment


@pytest.mark.asyncio
async def test_foreign_keys_unique_and_checks_are_enforced(db_session):
    user, environment = await create_owner(db_session)
    target = Target(
        environment_id=environment.id,
        host="auth.example.invalid",
        port=443,
        authorization_ref="approval-001",
    )
    db_session.add(target)
    await db_session.flush()
    db_session.add(
        Campaign(target_id=target.id, created_by_id=user.id, name="synthetic", status="invalid")
    )
    with pytest.raises(IntegrityError):
        await db_session.flush()
    await db_session.rollback()
    db_session.add(
        Target(
            environment_id=uuid4(),
            host="orphan.example.invalid",
            port=443,
            authorization_ref="approval-002",
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.flush()


@pytest.mark.asyncio
async def test_unique_constraints_reject_duplicate_identity(db_session):
    db_session.add(
        User(
            email_normalized="unique@example.invalid",
            password_hash="$argon2id$synthetic",
            display_name="First",
        )
    )
    await db_session.flush()
    db_session.add(
        User(
            email_normalized="unique@example.invalid",
            password_hash="$argon2id$synthetic",
            display_name="Second",
        )
    )
    with pytest.raises(IntegrityError):
        await db_session.flush()


@pytest.mark.asyncio
async def test_repository_requires_scope_and_paginates(db_session):
    _, environment = await create_owner(db_session)
    db_session.add_all(
        [
            Target(
                environment_id=environment.id,
                host=f"host-{i}.example.invalid",
                port=443,
                authorization_ref="approval",
            )
            for i in range(3)
        ]
    )
    await db_session.flush()
    result = await ScopedRepository(Target).list_page(
        db_session, scope=Target.environment_id == environment.id, limit=2, offset=1
    )
    assert result.total == 3
    assert len(result.items) == 2


@pytest.mark.asyncio
async def test_service_denies_without_owner_and_permission(db_session):
    user, environment = await create_owner(db_session)
    service = EnvironmentAccessService()
    with pytest.raises(EnvironmentAccessDenied):
        await service.require_permission(
            db_session, user_id=user.id, environment_id=environment.id, permission_key="target:read"
        )
    role = Role(role_key="lab_reader", display_name="Lab reader")
    permission = Permission(permission_key="target:read", description="Read own lab targets")
    db_session.add_all([role, permission])
    await db_session.flush()
    db_session.add_all(
        [
            UserRole(user_id=user.id, role_id=role.id),
            RolePermission(role_id=role.id, permission_id=permission.id),
        ]
    )
    await db_session.flush()
    scope = await service.require_permission(
        db_session, user_id=user.id, environment_id=environment.id, permission_key="target:read"
    )
    assert scope.environment_id == environment.id


@pytest.mark.asyncio
async def test_transaction_rolls_back_multiple_rows(db_session):
    user = User(
        email_normalized="rollback@example.invalid",
        password_hash="$argon2id$synthetic",
        display_name="Rollback",
    )
    with pytest.raises(RuntimeError):
        async with transaction(db_session):
            db_session.add(user)
            await db_session.flush()
            raise RuntimeError("abort synthetic transaction")
    assert (
        await db_session.scalar(
            select(User.id).where(User.email_normalized == user.email_normalized)
        )
        is None
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    [
        "valid",
        "no-permission",
        "disabled-user",
        "foreign-owner",
        "disabled-env",
        "disabled-target",
        "wrong-target",
        "wrong-port",
        "wrong-protocol",
        "unapproved",
        "draft",
        "policy-disabled",
        "foreign-campaign",
        "network-denial",
    ],
)
async def test_lab_dispatch_revalidates_permission_state_port_and_campaign(
    db_session, monkeypatch, change
):
    from app.services.lab_policy import LabDenied, LabPolicy, TargetProfile
    from app.services.lab_targets import TargetResolver
    from app.services.lab_transport import ProbeResult

    user, environment = await create_owner(db_session)
    role = Role(role_key="lab_executor", display_name="Synthetic executor")
    permission = Permission(permission_key="campaigns:run", description="Approved synthetic lab")
    db_session.add_all([role, permission])
    await db_session.flush()
    if change != "no-permission":
        db_session.add_all(
            [
                UserRole(user_id=user.id, role_id=role.id),
                RolePermission(role_id=role.id, permission_id=permission.id),
            ]
        )
    target = Target(
        environment_id=environment.id,
        host="juice-shop",
        port=3000,
        protocol="http",
        profile_key="juice-shop",
        enabled=True,
        authorization_ref="synthetic-approval",
    )
    db_session.add(target)
    await db_session.flush()
    campaign = Campaign(
        target_id=target.id,
        created_by_id=user.id,
        name="synthetic",
        status="queued",
        lab_authorized=True,
    )
    db_session.add(campaign)
    await db_session.flush()
    if change == "disabled-user":
        user.is_active = False
    if change == "disabled-env":
        environment.status = "disabled"
    if change == "disabled-target":
        target.enabled = False
    if change == "wrong-port":
        target.port = 80
    if change == "wrong-protocol":
        target.protocol = "ssh"
    if change == "unapproved":
        campaign.lab_authorized = False
    if change == "draft":
        campaign.status = "draft"
    if change in {"foreign-owner", "foreign-campaign"}:
        other = User(
            email_normalized="other@example.invalid",
            password_hash="synthetic",
            display_name="Other",
        )
        db_session.add(other)
        await db_session.flush()
        if change == "foreign-owner":
            environment.owner_user_id = other.id
        else:
            campaign.created_by_id = other.id
    await db_session.commit()
    policy = LabPolicy(
        enabled=change != "policy-disabled",
        max_probes_per_campaign=1,
        profiles={
            "juice-shop": TargetProfile(
                host="juice-shop",
                port=3000,
                protocol="http",
                addresses=("10.253.91.10",),
                networks=("10.253.91.0/24",),
                enabled=True,
            )
        },
    )
    resolver = TargetResolver(policy)
    ids = dict(
        user_id=user.id,
        environment_id=environment.id,
        target_id=uuid4() if change == "wrong-target" else target.id,
        campaign_id=campaign.id,
    )
    calls = []

    async def synthetic_observation(*_):
        calls.append(True)
        if change == "network-denial":
            raise LabDenied
        return ProbeResult("http", 200, 12)

    monkeypatch.setattr("app.services.lab_targets.observe", synthetic_observation)
    if change == "valid":
        assert (await resolver.probe(db_session, **ids)).status == 200
        with pytest.raises(LabDenied):
            await resolver.probe(db_session, **ids)
        assert len(calls) == 1
    else:
        with pytest.raises(LabDenied):
            await resolver.probe(db_session, **ids)
        assert len(calls) == (1 if change == "network-denial" else 0)
