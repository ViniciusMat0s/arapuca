"""Configuration validation tests."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_development_can_start_without_optional_services() -> None:
    settings = Settings(environment="development")

    assert settings.database_url is None
    assert settings.redis_url is None


def test_production_requires_database_and_redis_urls() -> None:
    with pytest.raises(ValidationError, match="production requires"):
        Settings(environment="production")


def test_database_url_requires_async_postgresql_driver() -> None:
    with pytest.raises(ValidationError, match=r"postgresql\+asyncpg"):
        Settings(database_url="postgresql://user:password@localhost/authlab")


def test_redis_url_rejects_unexpected_scheme() -> None:
    with pytest.raises(ValidationError, match="redis or rediss"):
        Settings(redis_url="http://localhost")


def test_readiness_timeout_is_bounded() -> None:
    with pytest.raises(ValidationError):
        Settings(readiness_timeout_seconds=20)


def test_cors_origin_rejects_path_components() -> None:
    with pytest.raises(ValidationError, match="without paths"):
        Settings(cors_origins=["https://ui.example.invalid/private"])
