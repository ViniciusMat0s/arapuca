"""Cookie-backed administrative authentication, MFA, and password recovery endpoints."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_auth_service, get_db_session, get_identity
from app.core.config import Settings
from app.schemas.auth import (
    AuthenticatedResponse,
    CsrfTokenResponse,
    LoginRequest,
    MfaCodeRequest,
    MfaEnabledResponse,
    MfaEnrollmentResponse,
    PasswordResetCompletion,
    PasswordResetRequest,
    SessionUser,
)
from app.services.authentication import (
    AuthenticatedIdentity,
    AuthenticationRateLimited,
    AuthenticationRejected,
    AuthenticationService,
)

router = APIRouter(prefix="/auth", tags=["authentication"])
Db = Annotated[AsyncSession, Depends(get_db_session)]
Service = Annotated[AuthenticationService, Depends(get_auth_service)]
Identity = Annotated[AuthenticatedIdentity, Depends(get_identity)]


def _require_same_origin(request: Request, settings: Settings) -> None:
    origin = request.headers.get("Origin")
    if origin is None:
        raise HTTPException(status_code=403, detail="Request origin is not allowed")
    expected = f"{request.url.scheme}://{request.url.netloc}".rstrip("/")
    allowed = {expected, *(str(item).rstrip("/") for item in settings.cors_origins)}
    if origin.rstrip("/") not in allowed:
        raise HTTPException(status_code=403, detail="Request origin is not allowed")


def _set_session_cookie(
    response: Response, service: AuthenticationService, raw_cookie: str, *, secure: bool
) -> None:
    response.set_cookie(
        key=service.settings.session_cookie_name,
        value=raw_cookie,
        max_age=service.settings.session_ttl_seconds,
        path="/",
        secure=secure,
        httponly=True,
        samesite="lax",
    )


@router.post("/login", response_model=AuthenticatedResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Db,
    service: Service,
) -> AuthenticatedResponse:
    _require_same_origin(request, service.settings)
    client_host = request.client.host if request.client is not None else "unknown"
    try:
        identity, issued = await service.login(
            db,
            email=payload.email,
            password=payload.password,
            mfa_code=payload.mfa_code,
            client_host=client_host,
            old_cookie=request.cookies.get(service.settings.session_cookie_name),
        )
    except AuthenticationRateLimited:
        raise HTTPException(
            status_code=429, detail="Authentication temporarily unavailable"
        ) from None
    except AuthenticationRejected:
        raise HTTPException(status_code=401, detail="Invalid credentials") from None
    _set_session_cookie(
        response,
        service,
        issued.session_cookie,
        secure=service.settings.session_cookie_secure or request.url.scheme == "https",
    )
    return AuthenticatedResponse(
        user=SessionUser(
            id=identity.user_id,
            email=identity.email,
            display_name=identity.display_name,
            roles=identity.role_keys,
        ),
        csrf_token=issued.csrf_token,
    )


@router.get("/me", response_model=SessionUser)
async def current_user(identity: Identity) -> SessionUser:
    return SessionUser(
        id=identity.user_id,
        email=identity.email,
        display_name=identity.display_name,
        roles=identity.role_keys,
    )


@router.post("/session/csrf", response_model=CsrfTokenResponse)
async def refresh_csrf_token(
    request: Request,
    response: Response,
    db: Db,
    service: Service,
) -> CsrfTokenResponse:
    _require_same_origin(request, service.settings)
    try:
        identity = await service.authenticate_session(
            db,
            request.cookies.get(service.settings.session_cookie_name),
            None,
            "GET",
        )
        token = await service.rotate_csrf_token(db, identity)
    except AuthenticationRejected:
        raise HTTPException(status_code=401, detail="Authentication required") from None
    response.headers["Cache-Control"] = "no-store"
    return CsrfTokenResponse(csrf_token=token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, db: Db, service: Service, identity: Identity) -> Response:
    await service.logout(db, identity)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        service.settings.session_cookie_name,
        path="/",
        secure=service.settings.session_cookie_secure or request.url.scheme == "https",
        httponly=True,
        samesite="lax",
    )
    return response


@router.post("/mfa/enroll", response_model=MfaEnrollmentResponse)
async def begin_mfa_enrollment(
    service: Service, db: Db, identity: Identity
) -> MfaEnrollmentResponse:
    try:
        secret, uri = await service.begin_mfa_enrollment(db, identity)
    except RuntimeError:
        raise HTTPException(status_code=503, detail="MFA enrollment unavailable") from None
    except AuthenticationRejected:
        raise HTTPException(status_code=409, detail="MFA is already enabled") from None
    return MfaEnrollmentResponse(secret=secret, provisioning_uri=uri)


@router.post("/mfa/enable", response_model=MfaEnabledResponse)
async def enable_mfa(
    payload: MfaCodeRequest,
    request: Request,
    response: Response,
    service: Service,
    db: Db,
    identity: Identity,
) -> MfaEnabledResponse:
    try:
        codes, issued = await service.enable_mfa(db, identity, payload.code)
    except AuthenticationRateLimited:
        raise HTTPException(status_code=429, detail="MFA temporarily unavailable") from None
    except AuthenticationRejected:
        raise HTTPException(status_code=400, detail="MFA confirmation failed") from None
    _set_session_cookie(
        response,
        service,
        issued.session_cookie,
        secure=service.settings.session_cookie_secure or request.url.scheme == "https",
    )
    return MfaEnabledResponse(recovery_codes=codes, csrf_token=issued.csrf_token)


@router.post("/mfa/disable", status_code=status.HTTP_204_NO_CONTENT)
async def disable_mfa(
    payload: MfaCodeRequest,
    request: Request,
    response: Response,
    service: Service,
    db: Db,
    identity: Identity,
) -> Response:
    try:
        issued = await service.disable_mfa(db, identity, payload.code)
    except AuthenticationRateLimited:
        raise HTTPException(status_code=429, detail="MFA temporarily unavailable") from None
    except AuthenticationRejected:
        raise HTTPException(status_code=403, detail="MFA change denied") from None
    _set_session_cookie(
        response,
        service,
        issued.session_cookie,
        secure=service.settings.session_cookie_secure or request.url.scheme == "https",
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT, headers=response.headers)


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
async def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Db,
    service: Service,
) -> dict[str, str]:
    _require_same_origin(request, service.settings)
    client_host = request.client.host if request.client is not None else "unknown"
    try:
        delivery = await service.begin_password_reset(
            db, email=payload.email, client_host=client_host
        )
    except AuthenticationRateLimited:
        # Identical status/body for unknown accounts and rate-limited requests.
        return {"detail": "If the account is eligible, recovery instructions will be sent."}
    if delivery is not None:
        factory = request.app.state.db_session_factory
        background_tasks.add_task(
            service.deliver_password_reset,
            factory,
            email=delivery[0],
            token=delivery[1],
        )
    return {"detail": "If the account is eligible, recovery instructions will be sent."}


@router.post("/password-reset/complete", status_code=status.HTTP_204_NO_CONTENT)
async def complete_password_reset(
    payload: PasswordResetCompletion,
    request: Request,
    db: Db,
    service: Service,
) -> Response:
    _require_same_origin(request, service.settings)
    client_host = request.client.host if request.client is not None else "unknown"
    try:
        await service.complete_password_reset(
            db,
            token=payload.token,
            new_password=payload.new_password,
            client_host=client_host,
        )
    except (AuthenticationRejected, ValueError):
        raise HTTPException(status_code=400, detail="Password recovery failed") from None
    except AuthenticationRateLimited:
        raise HTTPException(
            status_code=429, detail="Password recovery temporarily unavailable"
        ) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
