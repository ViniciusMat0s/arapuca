"""Admin-only registration from operator profiles; all execution uses internal IDs."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import _require_same_origin
from app.api.dependencies import get_auth_service, get_db_session, get_identity
from app.models import AuditLog, Campaign, Environment, Target
from app.schemas.auth import EnvironmentResponse
from app.schemas.lab import (
    EnvironmentCreate,
    EnvironmentState,
    ProbeResponse,
    TargetCreate,
    TargetResponse,
    TargetState,
    TaskTargetReference,
)
from app.services.authentication import AuthenticatedIdentity, AuthenticationService
from app.services.environment_access import EnvironmentAccessDenied, EnvironmentAccessService
from app.services.lab_policy import LabDenied, LabPolicy
from app.services.lab_targets import TargetResolver


def require_lab_origin(
    request: Request, service: Annotated[AuthenticationService, Depends(get_auth_service)]
) -> None:
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        _require_same_origin(request, service.settings)


router = APIRouter(tags=["authorized-laboratory"], dependencies=[Depends(require_lab_origin)])
Db = Annotated[AsyncSession, Depends(get_db_session)]
Identity = Annotated[AuthenticatedIdentity, Depends(get_identity)]
Service = Annotated[AuthenticationService, Depends(get_auth_service)]


def policy(request: Request) -> LabPolicy:
    return cast(LabPolicy, request.app.state.lab_policy)


async def admin(
    db: AsyncSession, identity: AuthenticatedIdentity, service: AuthenticationService
) -> None:
    if "administrator" not in identity.role_keys or not await service.has_permission(
        db, identity, "environments:manage"
    ):
        raise HTTPException(403, "Permission denied")


async def owned(
    db: AsyncSession, identity: AuthenticatedIdentity, environment_id: UUID
) -> Environment:
    environment = await db.scalar(
        select(Environment).where(
            Environment.id == environment_id, Environment.owner_user_id == identity.user_id
        )
    )
    if environment is None:
        raise HTTPException(404, "Resource not found")
    return environment


async def save(
    db: AsyncSession, identity: AuthenticatedIdentity, resource: UUID, action: str
) -> None:
    db.add(
        AuditLog(
            actor_user_id=identity.user_id,
            resource_type="lab",
            resource_id=str(resource),
            action=action,
            outcome="allowed",
        )
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Resource conflict") from None


@router.post("/admin/environments", status_code=201, response_model=EnvironmentResponse)
async def create_environment(
    payload: EnvironmentCreate, db: Db, identity: Identity, service: Service
) -> EnvironmentResponse:
    await admin(db, identity, service)
    value = Environment(owner_user_id=identity.user_id, name=payload.name, status=payload.status)
    db.add(value)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Resource conflict") from None
    response = EnvironmentResponse.model_validate(value)
    await save(db, identity, value.id, "lab_environment_created")
    return response


@router.patch("/admin/environments/{environment_id}", response_model=EnvironmentResponse)
async def update_environment(
    environment_id: UUID, payload: EnvironmentState, db: Db, identity: Identity, service: Service
) -> EnvironmentResponse:
    await admin(db, identity, service)
    value = await owned(db, identity, environment_id)
    value.status = payload.status
    response = EnvironmentResponse.model_validate(value)
    await save(db, identity, value.id, "lab_environment_state_changed")
    return response


@router.get("/environments/{environment_id}/targets", response_model=list[TargetResponse])
async def list_targets(
    environment_id: UUID,
    db: Db,
    identity: Identity,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[TargetResponse]:
    try:
        await EnvironmentAccessService().require_permission(
            db,
            user_id=identity.user_id,
            environment_id=environment_id,
            permission_key="environments:read",
        )
    except EnvironmentAccessDenied:
        raise HTTPException(404, "Resource not found") from None
    rows = await db.scalars(
        select(Target)
        .where(Target.environment_id == environment_id)
        .order_by(Target.id)
        .limit(limit)
        .offset(offset)
    )
    return [TargetResponse.model_validate(value) for value in rows]


@router.post(
    "/admin/environments/{environment_id}/targets", status_code=201, response_model=TargetResponse
)
async def create_target(
    environment_id: UUID,
    payload: TargetCreate,
    request: Request,
    db: Db,
    identity: Identity,
    service: Service,
) -> TargetResponse:
    await admin(db, identity, service)
    environment = await owned(db, identity, environment_id)
    if environment.status != "active":
        raise HTTPException(409, "Environment inactive")
    try:
        profile = policy(request).profile(payload.profile_key)
    except LabDenied:
        raise HTTPException(403, "Lab profile unavailable") from None
    value = Target(
        environment_id=environment_id,
        host=profile.host,
        port=profile.port,
        protocol=profile.protocol,
        profile_key=payload.profile_key,
        authorization_ref=payload.authorization_ref,
        enabled=payload.enabled,
    )
    db.add(value)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Resource conflict") from None
    response = TargetResponse.model_validate(value)
    await save(db, identity, value.id, "lab_target_registered")
    return response


@router.patch(
    "/admin/environments/{environment_id}/targets/{target_id}", response_model=TargetResponse
)
async def update_target(
    environment_id: UUID,
    target_id: UUID,
    payload: TargetState,
    db: Db,
    identity: Identity,
    service: Service,
) -> TargetResponse:
    await admin(db, identity, service)
    await owned(db, identity, environment_id)
    value = await db.scalar(
        select(Target).where(Target.id == target_id, Target.environment_id == environment_id)
    )
    if value is None:
        raise HTTPException(404, "Resource not found")
    value.enabled = payload.enabled
    response = TargetResponse.model_validate(value)
    await save(db, identity, value.id, "lab_target_state_changed")
    return response


@router.put("/admin/campaigns/{campaign_id}/target-authorization", response_model=TargetState)
async def authorize_campaign(
    campaign_id: UUID,
    payload: TargetState,
    request: Request,
    db: Db,
    identity: Identity,
    service: Service,
) -> TargetState:
    await admin(db, identity, service)
    campaign = await db.get(Campaign, campaign_id)
    if campaign is None or campaign.created_by_id != identity.user_id:
        raise HTTPException(404, "Resource not found")
    target = await db.get(Target, campaign.target_id)
    if target is None:
        raise HTTPException(404, "Resource not found")
    environment = await owned(db, identity, target.environment_id)
    if payload.enabled:
        if not target.enabled or environment.status != "active" or not target.profile_key:
            raise HTTPException(403, "Lab unavailable")
        try:
            profile = policy(request).profile(target.profile_key)
            if (target.host, target.port, target.protocol) != (
                profile.host,
                profile.port,
                profile.protocol,
            ):
                raise LabDenied
        except LabDenied:
            raise HTTPException(403, "Lab unavailable") from None
    campaign.lab_authorized = payload.enabled
    await save(db, identity, campaign.id, "lab_campaign_authorization_changed")
    return payload


@router.post("/lab/probe", response_model=ProbeResponse)
async def probe_target(
    payload: TaskTargetReference, request: Request, db: Db, identity: Identity
) -> ProbeResponse:
    try:
        result = await TargetResolver(policy(request)).probe(
            db,
            user_id=identity.user_id,
            environment_id=payload.environment_id,
            target_id=payload.target_id,
            campaign_id=payload.campaign_id,
        )
    except LabDenied:
        raise HTTPException(403, "Lab operation denied") from None
    return ProbeResponse(
        protocol=result.protocol, status=result.status, received_bytes=result.received_bytes
    )
