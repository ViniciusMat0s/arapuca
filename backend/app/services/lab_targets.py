"""Reauthorize IDs at dispatch; atomic persisted campaign budget across API processes."""

from uuid import UUID

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog, Campaign, Environment, Target
from app.services.environment_access import EnvironmentAccessDenied, EnvironmentAccessService
from app.services.lab_policy import LabDenied, LabPolicy, TargetProfile
from app.services.lab_transport import ProbeResult, observe


class TargetResolver:
    def __init__(self, policy: LabPolicy) -> None:
        self.policy = policy

    async def authorize(
        self,
        db: AsyncSession,
        *,
        user_id: UUID,
        environment_id: UUID,
        target_id: UUID,
        campaign_id: UUID,
    ) -> TargetProfile:
        try:
            await EnvironmentAccessService().require_permission(
                db, user_id=user_id, environment_id=environment_id, permission_key="campaigns:run"
            )
        except EnvironmentAccessDenied:
            raise LabDenied from None
        environment = await db.get(Environment, environment_id)
        target = await db.get(Target, target_id)
        campaign = await db.get(Campaign, campaign_id)
        if (
            environment is None
            or environment.status != "active"
            or target is None
            or not target.enabled
            or target.environment_id != environment_id
            or target.profile_key is None
            or campaign is None
            or campaign.target_id != target_id
            or campaign.created_by_id != user_id
            or not campaign.lab_authorized
            or campaign.status not in {"queued", "running"}
        ):
            raise LabDenied
        profile = self.policy.profile(target.profile_key)
        if (target.host, target.port, target.protocol) != (
            profile.host,
            profile.port,
            profile.protocol,
        ):
            raise LabDenied
        return profile

    async def probe(
        self,
        db: AsyncSession,
        *,
        user_id: UUID,
        environment_id: UUID,
        target_id: UUID,
        campaign_id: UUID,
    ) -> ProbeResult:
        profile = await self.authorize(
            db,
            user_id=user_id,
            environment_id=environment_id,
            target_id=target_id,
            campaign_id=campaign_id,
        )
        # One total bounded budget, shared by every instance; failures consume budget.
        consumed = await db.scalar(
            update(Campaign)
            .where(
                Campaign.id == campaign_id,
                Campaign.created_by_id == user_id,
                Campaign.target_id == target_id,
                Campaign.status.in_(("queued", "running")),
                Campaign.lab_authorized.is_(True),
                Campaign.probe_count < self.policy.max_probes_per_campaign,
            )
            .values(probe_count=Campaign.probe_count + 1)
            .returning(Campaign.id)
        )
        if consumed is None:
            await db.rollback()
            raise LabDenied
        db.add(
            AuditLog(
                actor_user_id=user_id,
                resource_type="campaign",
                resource_id=str(campaign_id),
                action="lab_probe_reserved",
                outcome="allowed",
            )
        )
        await db.commit()
        # Revalidate mutable authorization/state after reserving, immediately before I/O.
        db.expire_all()
        profile = await self.authorize(
            db,
            user_id=user_id,
            environment_id=environment_id,
            target_id=target_id,
            campaign_id=campaign_id,
        )
        await db.rollback()  # Do not hold a DB transaction over a network request.
        try:
            result = await observe(profile, self.policy)
        except LabDenied:
            db.add(
                AuditLog(
                    actor_user_id=user_id,
                    resource_type="campaign",
                    resource_id=str(campaign_id),
                    action="lab_probe",
                    outcome="denied",
                )
            )
            await db.commit()
            raise
        db.add(
            AuditLog(
                actor_user_id=user_id,
                resource_type="campaign",
                resource_id=str(campaign_id),
                action="lab_probe",
                outcome="allowed",
            )
        )
        await db.commit()
        return result
