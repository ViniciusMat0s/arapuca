"""ID-only network audit API; protocol, credentials and commands are never request inputs."""

from typing import cast

from fastapi import APIRouter, Depends, HTTPException, Request

from app.api.lab import Db, Identity, policy, require_lab_origin
from app.engines.network.credential_store import LabSecretStore
from app.engines.network.errors import ErrorCode, NetworkAuditError
from app.engines.network.models import AuditRequest, NetworkScope
from app.services.network_audit import NetworkResult, execute_audit

router = APIRouter(tags=["network-observation"], dependencies=[Depends(require_lab_origin)])


@router.post("/lab/network/audit", response_model=NetworkResult)
async def audit(
    payload: AuditRequest,
    request: Request,
    db: Db,
    identity: Identity,
) -> NetworkResult:
    scope = NetworkScope(
        user_id=identity.user_id,
        environment_id=payload.environment_id,
        target_id=payload.target_id,
        campaign_id=payload.campaign_id,
    )
    try:
        return await execute_audit(
            db,
            policy(request),
            cast(LabSecretStore, request.app.state.network_secrets),
            scope,
            payload.operation,
        )
    except NetworkAuditError as error:
        status = 502
        if error.code in {ErrorCode.SCOPE_DENIED, ErrorCode.BUDGET_DENIED}:
            status = 403
        elif error.code == ErrorCode.SECRET_UNAVAILABLE:
            status = 503
        elif error.code == ErrorCode.TIMEOUT:
            status = 504
        raise HTTPException(status, {"code": error.code.value}) from None
