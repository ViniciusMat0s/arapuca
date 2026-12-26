"""Typed process-environment configuration with production fail-closed checks."""

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import urlsplit

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration; secrets are accepted only from the process environment."""

    model_config = SettingsConfigDict(
        env_prefix="AUTHLAB_",
        env_file=None,
        extra="ignore",
        hide_input_in_errors=True,
    )

    app_name: str = "Distributed AuthLab"
    environment: Literal["development", "test", "lab", "staging", "production"] = "development"
    database_url: SecretStr | None = None
    redis_url: SecretStr | None = None
    session_cookie_name: str = "__Host-authlab"
    session_ttl_seconds: int = Field(default=1800, ge=60, le=86_400)
    cors_origins: list[AnyHttpUrl] = Field(default_factory=list)
    readiness_timeout_seconds: float = Field(default=1.0, gt=0, le=10)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @field_validator("cors_origins")
    @classmethod
    def validate_cors_origins(cls, origins: list[AnyHttpUrl]) -> list[AnyHttpUrl]:
        for origin in origins:
            if (
                origin.path not in {None, "", "/"}
                or origin.query is not None
                or origin.fragment is not None
                or origin.username is not None
            ):
                raise ValueError(
                    "AUTHLAB_CORS_ORIGINS entries must be origins without paths or credentials"
                )
        return origins

    @model_validator(mode="after")
    def validate_runtime_configuration(self) -> "Settings":
        if self.environment in {"lab", "staging", "production"}:
            if self.database_url is None or self.redis_url is None:
                raise ValueError(
                    f"{self.environment} requires AUTHLAB_DATABASE_URL and AUTHLAB_REDIS_URL"
                )

        if self.database_url is not None:
            try:
                database_url = urlsplit(self.database_url.get_secret_value())
                database_host = database_url.hostname
                database_path = database_url.path
            except ValueError:
                raise ValueError("AUTHLAB_DATABASE_URL is invalid") from None
            if (
                database_url.scheme != "postgresql+asyncpg"
                or database_host is None
                or database_path in {"", "/"}
            ):
                raise ValueError("AUTHLAB_DATABASE_URL is invalid")

        if self.redis_url is not None:
            try:
                redis_url = urlsplit(self.redis_url.get_secret_value())
                redis_host = redis_url.hostname
            except ValueError:
                raise ValueError("AUTHLAB_REDIS_URL is invalid") from None
            if redis_url.scheme not in {"redis", "rediss"} or redis_host is None:
                raise ValueError("AUTHLAB_REDIS_URL is invalid")

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load process environment and optional runtime-mounted Pydantic secrets."""
    secrets_dir = os.environ.get("AUTHLAB_SECRETS_DIR")
    if secrets_dir is None:
        return Settings()
    if not secrets_dir.strip():
        raise ValueError("AUTHLAB_SECRETS_DIR must point to an absolute mounted directory")

    directory = Path(secrets_dir)
    if not directory.is_absolute() or not directory.is_dir():
        raise ValueError("AUTHLAB_SECRETS_DIR must point to an absolute mounted directory")
    settings_class = cast(Any, Settings)
    return cast(Settings, settings_class(_secrets_dir=directory))
