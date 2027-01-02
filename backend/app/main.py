"""ASGI application entry point and HTTP boundary."""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

import structlog
from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.admin import router as admin_router
from app.api.auth import router as auth_router
from app.api.lab import router as lab_router
from app.api.network_audit import router as network_audit_router
from app.api.web_engine import router as web_engine_router
from app.core.config import Settings, get_settings
from app.core.database import database_connect_args
from app.core.health import DependencyReadiness, ReadinessChecker
from app.core.logging import configure_logging
from app.engines.network.credential_store import MountedLabSecretStore
from app.engines.web.client import WebEngine
from app.services.authentication import AuthenticationService
from app.services.lab_policy import load_policy
from app.services.rate_limit import InMemoryRateLimiter, RedisRateLimiter
from app.services.reset_delivery import SmtpPasswordResetDelivery

ReadinessFactory = Callable[[Settings], ReadinessChecker]


def create_app(
    settings: Settings | None = None,
    readiness_factory: ReadinessFactory = DependencyReadiness,
) -> FastAPI:
    """Build an application instance with explicit, validated configuration."""
    config = settings or get_settings()
    configure_logging(config.log_level)
    logger = structlog.get_logger(__name__)
    redis_client = (
        Redis.from_url(
            config.redis_url.get_secret_value(),
            socket_connect_timeout=config.readiness_timeout_seconds,
            socket_timeout=config.readiness_timeout_seconds,
        )
        if config.redis_url is not None
        else None
    )
    if redis_client is None and config.environment not in {"development", "test"}:
        raise ValueError("Distributed authentication rate limiting requires Redis")
    limiter = RedisRateLimiter(redis_client) if redis_client is not None else InMemoryRateLimiter()
    reset_delivery = (
        SmtpPasswordResetDelivery(config)
        if config.smtp_host is not None and config.password_reset_public_url is not None
        else None
    )
    authentication = AuthenticationService(config, limiter, reset_delivery)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        readiness = readiness_factory(config)
        application.state.readiness = readiness
        application.state.auth_service = authentication
        if not hasattr(application.state, "db_session_factory"):
            application.state.db_session_factory = None
        engine = None
        if config.database_url is not None and application.state.db_session_factory is None:
            engine = create_async_engine(
                config.database_url.get_secret_value(),
                pool_pre_ping=True,
                connect_args=database_connect_args(config),
            )
            application.state.db_session_factory = async_sessionmaker(
                engine, expire_on_commit=False
            )
        try:
            yield
        finally:
            await application.state.web_engine.aclose()
            await readiness.close()
            if engine is not None:
                await engine.dispose()
            if redis_client is not None:
                await redis_client.aclose()

    openapi_enabled = config.environment == "development"
    application = FastAPI(
        title=config.app_name,
        version="0.1.0",
        docs_url="/api/docs" if openapi_enabled else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if openapi_enabled else None,
        lifespan=lifespan,
    )
    application.state.auth_service = authentication
    application.state.lab_policy = load_policy(config.lab_policy_file)
    application.state.web_engine = WebEngine(application.state.lab_policy)
    application.state.network_secrets = MountedLabSecretStore(config.network_secrets_dir)

    health_router = APIRouter()
    business_router = APIRouter()
    business_router.include_router(web_engine_router)
    business_router.include_router(network_audit_router)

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
                    name: "ok" if succeeded else "unavailable" for name, succeeded in checks.items()
                },
            },
        )

    application.include_router(health_router, prefix="/health")
    application.include_router(business_router, prefix="/api")
    application.include_router(auth_router, prefix="/api")
    application.include_router(admin_router, prefix="/api")
    application.include_router(lab_router, prefix="/api")

    if config.cors_origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=[str(origin).rstrip("/") for origin in config.cors_origins],
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"],
            allow_headers=["Accept", "Content-Type", "X-CSRF-Token"],
            max_age=600,
        )

    @application.exception_handler(RequestValidationError)
    async def invalid_request_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        del request, exc
        return JSONResponse(status_code=422, content={"detail": "Invalid request"})

    @application.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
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
