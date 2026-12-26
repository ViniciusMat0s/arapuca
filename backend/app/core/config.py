"""Typed process-environment configuration with production fail-closed checks."""

from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import AnyHttpUrl, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration; secrets are accepted only from the process environment."""

    model_config = SettingsConfigDict(env_prefix="AUTHLAB_", env_file=None, extra="ignore")

    app_name: str = "Distributed AuthLab"
    environment: Literal["development", "test", "lab", "staging", "production"] = "development"
    database_url: SecretStr | None = None
    redis_url: SecretStr | None = None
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
        if self.environment == "production":
            if self.database_url is None or self.redis_url is None:
                raise ValueError("production requires AUTHLAB_DATABASE_URL and AUTHLAB_REDIS_URL")

        if self.database_url is not None:
            database_scheme = urlsplit(self.database_url.get_secret_value()).scheme
            if database_scheme != "postgresql+asyncpg":
                raise ValueError("AUTHLAB_DATABASE_URL must use postgresql+asyncpg")

        if self.redis_url is not None:
            redis_scheme = urlsplit(self.redis_url.get_secret_value()).scheme
            if redis_scheme not in {"redis", "rediss"}:
                raise ValueError("AUTHLAB_REDIS_URL must use redis or rediss")

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load settings once from the process environment."""
    return Settings()
