"""HTTP dependencies for database sessions and authenticated principals."""

from collections.abc import AsyncIterator
from typing import cast

from fastapi import HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.authentication import (
    AuthenticatedIdentity,
    AuthenticationRejected,
    AuthenticationService,
)


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    factory = getattr(request.app.state, "db_session_factory", None)
    if factory is None:
        raise HTTPException(status_code=503, detail="Authentication service unavailable")
    async with factory() as session:
        yield session


def get_auth_service(request: Request) -> AuthenticationService:
    service = getattr(request.app.state, "auth_service", None)
    if service is None:
        raise HTTPException(status_code=503, detail="Authentication service unavailable")
    return cast(AuthenticationService, service)


async def get_identity(request: Request) -> AuthenticatedIdentity:
    service = get_auth_service(request)
    factory = getattr(request.app.state, "db_session_factory", None)
    if factory is None:
        raise HTTPException(status_code=503, detail="Authentication service unavailable")
    async with factory() as session:
        try:
            return await service.authenticate_session(
                session,
                request.cookies.get(service.settings.session_cookie_name),
                request.headers.get("X-CSRF-Token"),
                request.method,
            )
        except AuthenticationRejected:
            raise HTTPException(status_code=401, detail="Authentication required") from None
