"""ASGI application entry point and HTTP boundary."""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

import structlog
from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import Settings, get_settings
from app.core.health import DependencyReadiness, ReadinessChecker
from app.core.logging import configure_logging

ReadinessFactory = Callable[[Settings], ReadinessChecker]


def create_app(
    settings: Settings | None = None,
    readiness_factory: ReadinessFactory = DependencyReadiness,
) -> FastAPI:
    """Build an application instance with explicit, validated configuration."""
    config = settings or get_settings()
    configure_logging(config.log_level)
    logger = structlog.get_logger(__name__)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        readiness = readiness_factory(config)
        application.state.readiness = readiness
        try:
            yield
        finally:
            await readiness.close()

    openapi_enabled = config.environment == "development"
    application = FastAPI(
        title=config.app_name,
        version="0.1.0",
        docs_url="/api/docs" if openapi_enabled else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if openapi_enabled else None,
        lifespan=lifespan,
    )

    health_router = APIRouter()
    business_router = APIRouter()

    @health_router.get("/live", tags=["health"])
    async def live() -> dict[str, str]:
        return {"status": "alive"}

    @health_router.get("/ready", tags=["health"])
    async def ready(request: Request) -> JSONResponse:
        checks = await request.app.state.readiness.check()
        ready_status = all(checks.values())
        return JSONResponse(
            status_code=200 if ready_status else 503,
            content={
                "status": "ready" if ready_status else "not_ready",
                "checks": {
                    name: "ok" if succeeded else "unavailable"
                    for name, succeeded in checks.items()
                },
            },
        )

    application.include_router(health_router, prefix="/health")
    application.include_router(business_router, prefix="/api")

    if config.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=[str(origin).rstrip("/") for origin in config.cors_origins],
            allow_credentials=False,
            allow_methods=["GET", "HEAD", "OPTIONS"],
            allow_headers=["Accept", "Content-Type"],
            max_age=600,
        )

    @application.exception_handler(RequestValidationError)
    async def invalid_request_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        del request, exc
        return JSONResponse(status_code=422, content={"detail": "Invalid request"})

    @application.exception_handler(StarletteHTTPException)
    async def http_error_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        del request
        if exc.status_code >= 500:
            return JSONResponse(
                status_code=exc.status_code,
                content={"detail": "Internal server error"},
            )
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    @application.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
        del request
        logger.error("unhandled_request_exception", error_type=type(exc).__name__)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    return application


app = create_app()
