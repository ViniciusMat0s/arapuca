"""Typed process-environment configuration with production fail-closed checks."""

import base64
import binascii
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
    database_password_file: Path | None = None
    lab_policy_file: Path | None = None
    network_secrets_dir: Path | None = None
    redis_url: SecretStr | None = None
    session_cookie_name: str = "authlab_session"
    session_ttl_seconds: int = Field(default=1800, ge=60, le=86_400)
    session_idle_timeout_seconds: int = Field(default=900, ge=60, le=86_400)
    session_cookie_secure: bool = False
    password_hash_memory_kib: int = Field(default=65_536, ge=8_192, le=1_048_576)
    password_hash_time_cost: int = Field(default=3, ge=1, le=10)
    password_hash_parallelism: int = Field(default=1, ge=1, le=8)
    password_min_length: int = Field(default=12, ge=12, le=256)
    login_rate_limit_count: int = Field(default=5, ge=1, le=100)
    login_rate_limit_window_seconds: int = Field(default=300, ge=10, le=3600)
    recovery_rate_limit_count: int = Field(default=3, ge=1, le=50)
    recovery_rate_limit_window_seconds: int = Field(default=900, ge=30, le=86_400)
    auth_encryption_key: SecretStr | None = None
    password_reset_public_url: AnyHttpUrl | None = None
    smtp_host: str | None = None
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: SecretStr | None = None
    smtp_password: SecretStr | None = None
    smtp_from_address: str | None = None
    smtp_timeout_seconds: float = Field(default=5.0, gt=0, le=30)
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
            if not self.session_cookie_secure:
                raise ValueError(
                    "secure session cookies are required outside development and tests"
                )
            if self.auth_encryption_key is None:
                raise ValueError(
                    "AUTHLAB_AUTH_ENCRYPTION_KEY is required outside development and tests"
                )
            if not all((self.password_reset_public_url, self.smtp_host, self.smtp_from_address)):
                raise ValueError(
                    "password reset URL, SMTP host, and sender are required in "
                    "lab, staging, and production"
                )
            if (
                self.password_reset_public_url is not None
                and self.password_reset_public_url.scheme != "https"
            ):
                raise ValueError("password reset URL must use HTTPS outside development and tests")
        if self.password_reset_public_url is not None and (
            self.password_reset_public_url.username is not None
            or self.password_reset_public_url.password is not None
            or self.password_reset_public_url.fragment is not None
        ):
            raise ValueError("password reset URL must not include credentials or a fragment")
        if (self.smtp_username is None) != (self.smtp_password is None):
            raise ValueError("SMTP username and password must be configured together")

        if self.auth_encryption_key is not None:
            try:
                encryption_key = base64.urlsafe_b64decode(
                    self.auth_encryption_key.get_secret_value().encode("ascii")
                )
            except (UnicodeEncodeError, binascii.Error, ValueError):
                raise ValueError(
                    "AUTHLAB_AUTH_ENCRYPTION_KEY must be a base64-encoded 32-byte key"
                ) from None
            if len(encryption_key) != 32:
                raise ValueError("AUTHLAB_AUTH_ENCRYPTION_KEY must be a base64-encoded 32-byte key")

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
            if database_url.password is not None and self.database_password_file is not None:
                raise ValueError(
                    "AUTHLAB_DATABASE_URL must omit credentials when a password file is set"
                )

        if self.database_password_file is not None and (
            not self.database_password_file.is_absolute()
            or not self.database_password_file.is_file()
        ):
            raise ValueError("AUTHLAB_DATABASE_PASSWORD_FILE must reference a mounted file")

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
