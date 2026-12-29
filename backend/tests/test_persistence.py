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
