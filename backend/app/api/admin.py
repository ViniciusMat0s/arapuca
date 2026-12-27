"""Explicit RBAC-protected administrative and environment resource endpoints."""

from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_auth_service, get_db_session, get_identity
from app.models import Environment
from app.schemas.auth import (
    EnvironmentResponse,
    RoleAssignmentRequest,
    RoleAssignmentResponse,
    RoleKey,
    UserInvitationRequest,
    UserInvitationResponse,
)
from app.services.authentication import (
    AuthenticatedIdentity,
    AuthenticationRejected,
    AuthenticationService,
    PasswordResetDeliveryUnavailable,
)
from app.services.environment_access import EnvironmentAccessDenied, EnvironmentAccessService

router = APIRouter(tags=["authorization"])
Db = Annotated[AsyncSession, Depends(get_db_session)]
Service = Annotated[AuthenticationService, Depends(get_auth_service)]
Identity = Annotated[AuthenticatedIdentity, Depends(get_identity)]


@router.post("/admin/users", status_code=201, response_model=UserInvitationResponse)
async def invite_user(
    payload: UserInvitationRequest,
    db: Db,
    service: Service,
    identity: Identity,
) -> UserInvitationResponse:
    if not await service.has_permission(db, identity, "users:manage"):
        raise HTTPException(status_code=403, detail="Permission denied")
    try:
        user_id = await service.invite_user(
            db,
            identity,
            email=payload.email,
            display_name=payload.display_name,
            role_keys=list(payload.roles),
        )
    except AuthenticationRejected:
        raise HTTPException(status_code=409, detail="User invitation conflict") from None
    except PasswordResetDeliveryUnavailable:
        raise HTTPException(status_code=503, detail="Invitation delivery unavailable") from None
    return UserInvitationResponse(user_id=user_id, roles=payload.roles)


@router.get("/environments/{environment_id}", response_model=EnvironmentResponse)
async def read_environment(environment_id: UUID, db: Db, identity: Identity) -> EnvironmentResponse:
    try:
        await EnvironmentAccessService().require_permission(
            db,
            user_id=identity.user_id,
            environment_id=environment_id,
            permission_key="environments:read",
        )
    except EnvironmentAccessDenied:
        raise HTTPException(status_code=404, detail="Environment not found") from None
    environment = await db.scalar(
        select(Environment).where(
            Environment.id == environment_id, Environment.owner_user_id == identity.user_id
        )
    )
    if environment is None:
        raise HTTPException(status_code=404, detail="Environment not found")
    return EnvironmentResponse.model_validate(environment)


@router.put("/admin/users/{user_id}/roles", response_model=RoleAssignmentResponse)
async def assign_roles(
    user_id: UUID,
    payload: RoleAssignmentRequest,
    request: Request,
    response: Response,
    db: Db,
    service: Service,
    identity: Identity,
) -> RoleAssignmentResponse:
    if not await service.has_permission(db, identity, "users:manage"):
        raise HTTPException(status_code=403, detail="Permission denied")
    try:
        role_keys, revoked_count, replacement = await service.assign_roles(
            db, identity, user_id, list(payload.roles)
        )
    except AuthenticationRejected:
        raise HTTPException(status_code=400, detail="Role assignment denied") from None
    if replacement is not None:
        response.set_cookie(
            key=service.settings.session_cookie_name,
            value=replacement.session_cookie,
            max_age=service.settings.session_ttl_seconds,
            path="/",
            secure=service.settings.session_cookie_secure or request.url.scheme == "https",
            httponly=True,
            samesite="lax",
        )
    return RoleAssignmentResponse(
        user_id=user_id,
        roles=cast(list[RoleKey], list(role_keys)),
        revoked_sessions=revoked_count,
        csrf_token=replacement.csrf_token if replacement else None,
    )
