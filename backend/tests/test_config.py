"""Configuration validation tests."""

import logging
from pathlib import Path

import pytest
import structlog
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.database import database_connect_args


def test_development_can_start_without_optional_services() -> None:
    settings = Settings(environment="development")

    assert settings.database_url is None
    assert settings.redis_url is None


def test_production_requires_database_and_redis_urls() -> None:
    with pytest.raises(ValidationError, match="production requires"):
        Settings(environment="production")


@pytest.mark.parametrize("environment", ["lab", "staging", "production"])
def test_deployed_environments_require_both_service_urls(environment: str) -> None:
    with pytest.raises(ValidationError, match=f"{environment} requires"):
        Settings(environment=environment)


@pytest.mark.parametrize("environment", ["development", "test", "lab", "staging", "production"])
def test_each_environment_loads_its_own_explicit_values(environment: str) -> None:
    database_url = f"postgresql+asyncpg://{environment}:synthetic@localhost/{environment}"
    redis_url = "redis://localhost:6379/0"

    if environment in {"lab", "staging", "production"}:
        settings = Settings(
            environment=environment,
            database_url=database_url,
            redis_url=redis_url,
            session_cookie_secure=True,
            auth_encryption_key="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
            password_reset_public_url="https://app.example.invalid/recover",
            smtp_host="mail.example.invalid",
            smtp_from_address="authlab@example.invalid",
        )
    else:
        settings = Settings(environment=environment)

    assert settings.environment == environment
    if environment in {"lab", "staging", "production"}:
        assert settings.database_url is not None


def test_database_url_requires_async_postgresql_driver() -> None:
    with pytest.raises(ValidationError, match="AUTHLAB_DATABASE_URL is invalid"):
        Settings(database_url="postgresql://user:password@localhost/authlab")


def test_redis_url_rejects_unexpected_scheme() -> None:
    with pytest.raises(ValidationError, match="AUTHLAB_REDIS_URL is invalid"):
        Settings(redis_url="http://localhost")


def test_database_validation_error_does_not_echo_url_or_password() -> None:
    private_value = "postgresql://never-log-this-password@localhost/authlab"

    with pytest.raises(ValidationError) as captured:
        Settings(database_url=private_value)

    assert private_value not in str(captured.value)
    assert "never-log-this-password" not in str(captured.value)


def test_database_password_can_be_read_from_a_separate_mounted_file(tmp_path: Path) -> None:
    password_file = tmp_path / "db_password"
    password_file.write_text("synthetic-db-password\n", encoding="utf-8")
    url = "postgresql+asyncpg://authlab@localhost/authlab"
    settings = Settings(database_url=url, database_password_file=password_file)

    assert settings.database_url is not None
    assert settings.database_url.get_secret_value() == url
    assert database_connect_args(settings) == {"password": "synthetic-db-password"}


def test_database_password_file_rejects_url_credentials(tmp_path: Path) -> None:
    password_file = tmp_path / "db_password"
    password_file.write_text("synthetic-db-password", encoding="utf-8")
    with pytest.raises(ValidationError, match="must omit credentials"):
        Settings(
            database_url="postgresql+asyncpg://authlab:synthetic-db-password@localhost/authlab",
            database_password_file=password_file,
        )


def test_database_password_file_failure_does_not_emit_secret(tmp_path: Path) -> None:
    password_file = tmp_path / "db_password"
    password_file.write_text("synthetic-db-password", encoding="utf-8")
    settings = Settings(
        database_url="postgresql+asyncpg://authlab@localhost/authlab",
        database_password_file=password_file,
    )
    password_file.unlink()

    with pytest.raises(
        RuntimeError, match="AUTHLAB_DATABASE_PASSWORD_FILE is unavailable"
    ) as captured:
        database_connect_args(settings)
    assert "synthetic-db-password" not in str(captured.value)


def test_secret_values_are_redacted_in_model_repr_and_json() -> None:
    private_value = "postgresql+asyncpg://runtime-only-password@localhost/authlab"
    settings = Settings(database_url=private_value)

    assert private_value not in repr(settings)
    assert private_value not in settings.model_dump_json()
    assert "runtime-only-password" not in settings.model_dump_json()


def test_readiness_timeout_is_bounded() -> None:
    with pytest.raises(ValidationError):
        Settings(readiness_timeout_seconds=20)


def test_session_ttl_is_bounded() -> None:
    with pytest.raises(ValidationError):
        Settings(session_ttl_seconds=30)


def test_cors_origin_rejects_path_components() -> None:
    with pytest.raises(ValidationError, match="without paths"):
        Settings(cors_origins=["https://ui.example.invalid/private"])


def test_vite_environment_variables_are_not_read(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AUTHLAB_DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "VITE_AUTHLAB_DATABASE_URL",
        "postgresql+asyncpg://frontend-value@localhost/authlab",
    )

    assert Settings(environment="development").database_url is None


def test_mounted_secret_files_are_supported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret_dir = tmp_path / "runtime-secrets"
    secret_dir.mkdir()
    (secret_dir / "AUTHLAB_DATABASE_URL").write_text(
        "postgresql+asyncpg://lab-user:synthetic-value@localhost/authlab\n", encoding="utf-8"
    )
    (secret_dir / "AUTHLAB_REDIS_URL").write_text("redis://localhost:6379/0\n", encoding="utf-8")
    (secret_dir / "AUTHLAB_SESSION_COOKIE_SECURE").write_text("true\n", encoding="utf-8")
    (secret_dir / "AUTHLAB_AUTH_ENCRYPTION_KEY").write_text(
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\n", encoding="utf-8"
    )
    (secret_dir / "AUTHLAB_PASSWORD_RESET_PUBLIC_URL").write_text(
        "https://app.example.invalid/recover\n", encoding="utf-8"
    )
    (secret_dir / "AUTHLAB_SMTP_HOST").write_text("mail.example.invalid\n", encoding="utf-8")
    (secret_dir / "AUTHLAB_SMTP_FROM_ADDRESS").write_text(
        "authlab@example.invalid\n", encoding="utf-8"
    )
    monkeypatch.setenv("AUTHLAB_ENVIRONMENT", "lab")
    monkeypatch.setenv("AUTHLAB_SECRETS_DIR", str(secret_dir))
    monkeypatch.delenv("AUTHLAB_DATABASE_URL", raising=False)
    monkeypatch.delenv("AUTHLAB_REDIS_URL", raising=False)
    get_settings.cache_clear()

    settings = get_settings()

    assert settings.environment == "lab"
    assert settings.database_url is not None
    assert settings.redis_url is not None


def test_process_environment_overrides_mounted_secret_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret_dir = tmp_path / "runtime-secrets"
    secret_dir.mkdir()
    (secret_dir / "AUTHLAB_DATABASE_URL").write_text(
        "postgresql+asyncpg://file-user:file-value@localhost/authlab\n", encoding="utf-8"
    )
    (secret_dir / "AUTHLAB_REDIS_URL").write_text("redis://localhost:6379/0\n", encoding="utf-8")
    (secret_dir / "AUTHLAB_SESSION_COOKIE_SECURE").write_text("true\n", encoding="utf-8")
    (secret_dir / "AUTHLAB_AUTH_ENCRYPTION_KEY").write_text(
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=\n", encoding="utf-8"
    )
    (secret_dir / "AUTHLAB_PASSWORD_RESET_PUBLIC_URL").write_text(
        "https://app.example.invalid/recover\n", encoding="utf-8"
    )
    (secret_dir / "AUTHLAB_SMTP_HOST").write_text("mail.example.invalid\n", encoding="utf-8")
    (secret_dir / "AUTHLAB_SMTP_FROM_ADDRESS").write_text(
        "authlab@example.invalid\n", encoding="utf-8"
    )
    monkeypatch.setenv("AUTHLAB_ENVIRONMENT", "lab")
    monkeypatch.setenv("AUTHLAB_SECRETS_DIR", str(secret_dir))
    monkeypatch.setenv(
        "AUTHLAB_DATABASE_URL",
        "postgresql+asyncpg://environment-user:environment-value@localhost/authlab",
    )
    monkeypatch.setenv("AUTHLAB_SESSION_COOKIE_SECURE", "true")
    monkeypatch.delenv("AUTHLAB_REDIS_URL", raising=False)
    get_settings.cache_clear()

    settings = get_settings()

    assert settings.database_url is not None
    assert "environment-user" in settings.database_url.get_secret_value()
    assert settings.redis_url is not None
    assert "file-value" not in settings.database_url.get_secret_value()
    get_settings.cache_clear()


def test_missing_mounted_secret_directory_fails_without_echoing_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_path = "C:/private/runtime/authlab-secrets"
    monkeypatch.setenv("AUTHLAB_SECRETS_DIR", private_path)
    get_settings.cache_clear()

    with pytest.raises(ValueError) as captured:
        get_settings()

    assert private_path not in str(captured.value)
    get_settings.cache_clear()


def test_empty_mounted_secret_directory_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTHLAB_SECRETS_DIR", "")
    get_settings.cache_clear()

    with pytest.raises(ValueError, match="absolute mounted directory"):
        get_settings()

    get_settings.cache_clear()


def test_logging_settings_object_does_not_emit_secret(caplog: pytest.LogCaptureFixture) -> None:
    private_value = "postgresql+asyncpg://never-emit-this@localhost/authlab"
    settings = Settings(database_url=private_value)
    logger = structlog.get_logger("authlab.config.test")

    with caplog.at_level(logging.INFO):
        logger.info("settings_loaded", settings=settings)

    assert private_value not in caplog.text
    assert "never-emit-this" not in caplog.text
