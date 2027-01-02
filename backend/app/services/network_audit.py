"""Backend-only authorization, durable quotas and persistence for injected network adapters."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.engines.network.base import NetworkGrant
from app.engines.network.credential_store import LabSecretStore
from app.engines.network.errors import ErrorCode, NetworkAuditError, ScopeDenied
from app.engines.network.models import (
    ConfigurationInspection,
    EnvironmentValidation,
    NetworkOperation,
    NetworkScope,
    SecurityEventBatch,
)
from app.engines.network.registry import create_adapter
from app.models import AuditLog, Campaign, Environment, TestEvent
from app.services.lab_policy import LabDenied, LabPolicy
from app.services.lab_targets import TargetResolver

NetworkResult = EnvironmentValidation | ConfigurationInspection | SecurityEventBatch


class BackendNetworkAccess:
    def __init__(self, db: AsyncSession, policy: LabPolicy) -> None:
        self.db = db
        self.policy = policy
        self.reserved = False

    async def authorize(self, scope: NetworkScope) -> NetworkGrant:
        if not self.policy.network_enabled:
            raise ScopeDenied
        self.db.expire_all()
        try:
            profile = await TargetResolver(self.policy).authorize(self.db, **scope.model_dump())
        except LabDenied:
            await self.db.rollback()
            raise ScopeDenied from None
        await self.db.rollback()  # Never hold a transaction while adapter performs network I/O.
        if profile.protocol != "ssh" or profile.ssh_secret_id is None:
            raise ScopeDenied
        return NetworkGrant(
            scope=scope,
            profile=profile,
            timeout_seconds=self.policy.timeout_seconds,
            max_response_bytes=min(self.policy.max_response_bytes, 16384),
        )

    async def reserve(self, scope: NetworkScope) -> NetworkGrant:
        grant = await self.authorize(scope)
        db = self.db
        if db.bind is None:
            raise ScopeDenied
        if db.bind.dialect.name == "postgresql":
            clock = await db.scalar(select(func.current_timestamp()))
            if not isinstance(clock, datetime):
                raise ScopeDenied
            now = clock
        elif db.bind.dialect.name == "sqlite":
            clock = await db.scalar(select(func.strftime("%Y-%m-%d %H:%M:%f", "now")))
            now = datetime.fromisoformat(str(clock)).replace(tzinfo=UTC)
        else:
            raise ScopeDenied
        environment = await db.scalar(
            update(Environment)
            .where(
                Environment.id == scope.environment_id,
                Environment.status == "active",
                Environment.network_request_count
                < self.policy.network_max_requests_per_environment,
                or_(Environment.network_next_at.is_(None), Environment.network_next_at <= now),
            )
            .values(
                network_request_count=Environment.network_request_count + 1,
                network_next_at=now + timedelta(seconds=self.policy.network_min_interval_seconds),
            )
            .returning(Environment.id)
        )
        campaign = await db.scalar(
            update(Campaign)
            .where(
                Campaign.id == scope.campaign_id,
                Campaign.target_id == scope.target_id,
                Campaign.created_by_id == scope.user_id,
                Campaign.lab_authorized.is_(True),
                Campaign.status.in_(("queued", "running")),
                Campaign.probe_count < self.policy.max_probes_per_campaign,
            )
            .values(probe_count=Campaign.probe_count + 1)
            .returning(Campaign.id)
        )
        if environment is None or campaign is None:
            await db.rollback()
            raise NetworkAuditError(ErrorCode.BUDGET_DENIED)
        db.add(
            AuditLog(
                actor_user_id=scope.user_id,
                resource_type="campaign",
                resource_id=str(scope.campaign_id),
                action="network_audit_reserved",
                outcome="allowed",
            )
        )
        await db.commit()
        self.reserved = True
        fresh = await self.authorize(scope)
        await db.rollback()
        if fresh != grant:
            raise ScopeDenied
        return fresh


async def execute_audit(
    db: AsyncSession,
    policy: LabPolicy,
    secrets: LabSecretStore,
    scope: NetworkScope,
    operation: NetworkOperation,
) -> NetworkResult:
    access = BackendNetworkAccess(db, policy)
    grant = await access.authorize(scope)
    adapter = create_adapter(grant.profile.protocol, scope, access, secrets)
    try:
        result: NetworkResult
        if operation == NetworkOperation.VALIDATE:
            result = await adapter.validate_environment()
        elif operation == NetworkOperation.CONFIGURATION:
            result = await adapter.inspect_configuration()
        else:
            result = await adapter.collect_security_events()
        if operation != NetworkOperation.VALIDATE:
            # Result contains only closed models and static limitations, not remote payloads.
            db.add(
                TestEvent(
                    id=result.context.evidence_id,
                    campaign_id=scope.campaign_id,
                    event_type="network_" + operation.value + "_observed",
                    sanitized_metadata=result.model_dump(mode="json"),
                )
            )
            await db.commit()
        return result
    except NetworkAuditError as error:
        await db.rollback()
        if access.reserved:
            db.add(
                AuditLog(
                    actor_user_id=scope.user_id,
                    resource_type="campaign",
                    resource_id=str(scope.campaign_id),
                    action="network_audit_" + error.code.value,
                    outcome="denied",
                )
            )
            await db.commit()
        raise
    finally:
        await adapter.close()
