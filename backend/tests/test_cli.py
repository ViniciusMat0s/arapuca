"""Bootstrap command tests; no real database or credentials are used."""

import sys

import pytest
from pydantic import SecretStr

import app.cli as cli
from app.core.config import Settings


def test_bootstrap_cli_fails_closed_without_database(monkeypatch) -> None:
    monkeypatch.setattr(cli, "get_settings", lambda: Settings(environment="development"))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "app.cli",
            "bootstrap-admin",
            "--email",
            "admin@example.invalid",
            "--display-name",
            "Admin",
        ],
    )
    with pytest.raises(SystemExit, match="DATABASE_URL"):
        cli.main()


def test_bootstrap_cli_rejects_password_confirmation_mismatch(monkeypatch) -> None:
    settings = Settings(
        environment="development",
        database_url="postgresql+asyncpg://synthetic:synthetic@localhost/authlab",
        auth_encryption_key=SecretStr("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
    )
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    prompts = iter(["synthetic secure password 1!", "synthetic secure password 2!"])
    monkeypatch.setattr(cli, "getpass", lambda _prompt: next(prompts))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "app.cli",
            "bootstrap-admin",
            "--email",
            "admin@example.invalid",
            "--display-name",
            "Admin",
        ],
    )
    with pytest.raises(SystemExit, match="did not match"):
        cli.main()


def test_bootstrap_cli_prints_bootstrap_mfa_once(monkeypatch, capsys) -> None:
    settings = Settings(
        environment="development",
        database_url="postgresql+asyncpg://synthetic:synthetic@localhost/authlab",
        auth_encryption_key=SecretStr("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="),
    )

    class FakeSessionContext:
        async def __aenter__(self):
            return object()

        async def __aexit__(self, *_args) -> None:
            return None

    class FakeEngine:
        disposed = False

        async def dispose(self) -> None:
            self.disposed = True

    fake_engine = FakeEngine()
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "create_async_engine", lambda *_args, **_kwargs: fake_engine)
    monkeypatch.setattr(
        cli, "async_sessionmaker", lambda *_args, **_kwargs: lambda: FakeSessionContext()
    )
    monkeypatch.setattr(cli, "getpass", lambda _prompt: "synthetic secure password 1!")

    class FakeAuthService:
        def __init__(self, *_args) -> None:
            pass

        async def bootstrap_initial_admin(self, *_args, **_kwargs):
            return "SYNTHETIC-TOTP-SECRET", ["RECOVERY-ONE", "RECOVERY-TWO"]

    monkeypatch.setattr(cli, "AuthenticationService", FakeAuthService)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "app.cli",
            "bootstrap-admin",
            "--email",
            "admin@example.invalid",
            "--display-name",
            "Admin",
        ],
    )
    cli.main()
    captured = capsys.readouterr().out
    assert "SYNTHETIC-TOTP-SECRET" in captured
    assert "RECOVERY-ONE" in captured
    assert fake_engine.disposed
