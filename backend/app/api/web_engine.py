"""Authenticated ID-only observation endpoints; CSRF/Origin and ownership are mandatory."""

from typing import cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.lab import Db, Identity, require_lab_origin
from app.engines.web.client import WebEngine
from app.engines.web.models import ObservationRequest, ObservationResult, Scope, SessionRequest
from app.services.lab_policy import LabDenied

router = APIRouter(tags=["web-observation"], dependencies=[Depends(require_lab_origin)])


def engine(request: Request) -> WebEngine:
    return cast(WebEngine, request.app.state.web_engine)


@router.post("/lab/web/sessions")
async def create_session(
    payload: SessionRequest,
    request: Request,
    db: Db,
    identity: Identity,
) -> dict[str, UUID]:
    scope = Scope(user_id=identity.user_id, **payload.model_dump())
    try:
        client_id = await engine(request).create_session(db, scope)
    except LabDenied:
        raise HTTPException(403, "Web observation denied") from None
    return {"synthetic_client_id": client_id}


@router.post("/lab/web/sessions/{client_id}/revoke", status_code=204)
async def revoke_session(
    client_id: UUID,
    payload: SessionRequest,
    request: Request,
    db: Db,
    identity: Identity,
) -> None:
    scope = Scope(user_id=identity.user_id, **payload.model_dump())
    try:
        await engine(request).authorize(db, scope)
        engine(request).sessions.revoke(client_id, scope)
    except LabDenied:
        raise HTTPException(403, "Web observation denied") from None


@router.post("/lab/web/observe", response_model=ObservationResult)
async def observe(
    payload: ObservationRequest,
    request: Request,
    db: Db,
    identity: Identity,
) -> ObservationResult:
    scope = Scope(
        user_id=identity.user_id,
        environment_id=payload.environment_id,
        target_id=payload.target_id,
        campaign_id=payload.campaign_id,
    )
    try:
        return await engine(request).observe(
            db, scope, payload.synthetic_client_id, payload.scenario
        )
    except LabDenied:
        raise HTTPException(403, "Web observation denied") from None
