"""ASGI-level health endpoint tests with controlled dependency outcomes."""

import asyncio

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app.core.health as health_module
from app.core.config import Settings
from app.core.health import DependencyReadiness, ReadinessChecker
from app.main import create_app


class FixedReadiness:
    """Deterministic test dependency status."""

    def __init__(self, checks: dict[str, bool]) -> None:
        self._checks = checks

    async def check(self) -> dict[str, bool]:
        return self._checks

    async def close(self) -> None:
        return None


def make_test_app(checks: dict[str, bool] | None = None):
    def factory(settings: Settings) -> ReadinessChecker:
        if checks is None:
            return DependencyReadiness(settings)
        return FixedReadiness(checks)

    return create_app(Settings(environment="test"), readiness_factory=factory)


def test_liveness_does_not_require_external_services() -> None:
    with TestClient(make_test_app()) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_readiness_fails_safely_when_services_are_not_configured() -> None:
    with TestClient(make_test_app()) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "unavailable", "redis": "unavailable"},
    }


def test_readiness_passes_only_when_every_dependency_is_available() -> None:
    with TestClient(make_test_app({"database": True, "redis": True})) as client:
        response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "redis": "ok"},
    }


def test_readiness_does_not_report_connection_details() -> None:
    checks = {"database": False, "redis": False}
    with TestClient(make_test_app(checks)) as client:
        response = client.get("/health/ready")

    assert "password" not in response.text
    assert "localhost" not in response.text


def test_openapi_is_enabled_only_in_development() -> None:
    development = create_app(Settings(environment="development"))
    test_app = create_app(Settings(environment="test"))

    assert development.docs_url == "/api/docs"
    assert development.openapi_url == "/api/openapi.json"
    assert test_app.docs_url is None
    assert test_app.openapi_url is None


def test_cors_allows_only_configured_origin() -> None:
    settings = Settings(environment="test", cors_origins=["https://ui.example.invalid"])
    with TestClient(create_app(settings)) as client:
        allowed = client.options(
            "/health/live",
            headers={
                "Origin": "https://ui.example.invalid",
                "Access-Control-Request-Method": "GET",
            },
        )
        denied = client.options(
            "/health/live",
            headers={
                "Origin": "https://other.example.invalid",
                "Access-Control-Request-Method": "GET",
            },
        )

    assert allowed.headers["access-control-allow-origin"] == "https://ui.example.invalid"
    assert "access-control-allow-origin" not in denied.headers


def test_unhandled_exception_response_does_not_expose_exception_text() -> None:
    application = make_test_app()

    @application.get("/api/test-error")
    async def _raise() -> None:
        raise RuntimeError("private-internal-detail")

    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/api/test-error")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "private-internal-detail" not in response.text


def test_server_http_exception_response_is_sanitized() -> None:
    application = make_test_app()

    @application.get("/api/test-http-error")
    async def _raise() -> None:
        raise HTTPException(status_code=503, detail="private-backend-detail")

    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/api/test-http-error")

    assert response.status_code == 503
    assert response.json() == {"detail": "Internal server error"}
    assert "private-backend-detail" not in response.text


def test_validation_error_response_does_not_echo_invalid_input() -> None:
    application = make_test_app()

    @application.get("/api/test-validation")
    async def _validate(count: int) -> dict[str, int]:
        return {"count": count}

    with TestClient(application) as client:
        response = client.get("/api/test-validation", params={"count": "sensitive-value"})

    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid request"}
    assert "sensitive-value" not in response.text


class FakeConnection:
    def __init__(self, failure: Exception | None = None, delay: float = 0) -> None:
        self._failure = failure
        self._delay = delay

    async def __aenter__(self) -> "FakeConnection":
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._failure is not None:
            raise self._failure
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    async def execute(self, _statement: object) -> None:
        return None


class FakeEngine:
    def __init__(self, connection: FakeConnection) -> None:
        self._connection = connection
        self.disposed = False

    def connect(self) -> FakeConnection:
        return self._connection

    async def dispose(self) -> None:
        self.disposed = True


class FakeRedis:
    def __init__(self, failure: Exception | None = None, delay: float = 0) -> None:
        self._failure = failure
        self._delay = delay
        self.closed = False

    async def ping(self) -> bool:
        if self._delay:
            await asyncio.sleep(self._delay)
        if self._failure is not None:
            raise self._failure
        return True

    async def aclose(self) -> None:
        self.closed = True


def install_fake_clients(
    monkeypatch: pytest.MonkeyPatch, engine: FakeEngine, redis: FakeRedis
) -> None:
    class RedisFactory:
        @staticmethod
        def from_url(*_args: object, **_kwargs: object) -> FakeRedis:
            return redis

    monkeypatch.setattr(health_module, "create_async_engine", lambda *_args, **_kwargs: engine)
    monkeypatch.setattr(health_module, "Redis", RedisFactory)


@pytest.mark.asyncio
async def test_configured_dependencies_are_probed_and_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = FakeEngine(FakeConnection())
    redis = FakeRedis()
    install_fake_clients(monkeypatch, engine, redis)
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/authlab",
        redis_url="redis://localhost:6379/0",
    )

    checker = DependencyReadiness(settings)
    assert await checker.check() == {"database": True, "redis": True}
    await checker.close()

    assert engine.disposed
    assert redis.closed


@pytest.mark.asyncio
async def test_dependency_errors_are_sanitized_as_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = FakeEngine(FakeConnection(RuntimeError("private-db-detail")))
    redis = FakeRedis(RuntimeError("private-redis-detail"))
    install_fake_clients(monkeypatch, engine, redis)
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/authlab",
        redis_url="redis://localhost:6379/0",
    )

    checker = DependencyReadiness(settings)
    assert await checker.check() == {"database": False, "redis": False}
    await checker.close()


@pytest.mark.asyncio
async def test_dependency_probes_are_bounded_by_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    engine = FakeEngine(FakeConnection(delay=0.05))
    redis = FakeRedis(delay=0.05)
    install_fake_clients(monkeypatch, engine, redis)
    settings = Settings(
        database_url="postgresql+asyncpg://test:test@localhost/authlab",
        redis_url="redis://localhost:6379/0",
        readiness_timeout_seconds=0.001,
    )

    checker = DependencyReadiness(settings)
    assert await checker.check() == {"database": False, "redis": False}
    await checker.close()
