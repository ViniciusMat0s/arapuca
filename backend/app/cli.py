"""Security-sensitive administrative commands; secrets are prompted, never CLI arguments."""

import argparse
import asyncio
from getpass import getpass

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.database import database_connect_args
from app.services.authentication import AuthenticationRejected, AuthenticationService
from app.services.rate_limit import InMemoryRateLimiter
from app.services.totp import provisioning_uri


async def _bootstrap(email: str, display_name: str) -> None:
    settings = get_settings()
    if settings.database_url is None:
        raise SystemExit("AUTHLAB_DATABASE_URL must be configured before bootstrap")
    if settings.auth_encryption_key is None:
        raise SystemExit("AUTHLAB_AUTH_ENCRYPTION_KEY must be configured before bootstrap")
    password = getpass("New administrator password: ")
    confirmation = getpass("Repeat administrator password: ")
    if password != confirmation:
        raise SystemExit("Passwords did not match")
    engine = create_async_engine(
        settings.database_url.get_secret_value(),
        pool_pre_ping=True,
        connect_args=database_connect_args(settings),
    )
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            try:
                secret, recovery_codes = await AuthenticationService(
                    settings, InMemoryRateLimiter()
                ).bootstrap_initial_admin(
                    session, email=email, display_name=display_name, password=password
                )
            except AuthenticationRejected:
                raise SystemExit("Bootstrap is already completed or users already exist") from None
    finally:
        await engine.dispose()
    print("Administrator created. Store these MFA recovery values securely; they are shown once.")
    print(f"TOTP provisioning URI: {provisioning_uri(secret, email.strip().casefold())}")
    print("Recovery codes:")
    for recovery_code in recovery_codes:
        print(recovery_code)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    bootstrap = commands.add_parser(
        "bootstrap-admin", help="create the one-time first administrator"
    )
    bootstrap.add_argument("--email", required=True)
    bootstrap.add_argument("--display-name", required=True)
    args = parser.parse_args()
    if args.command == "bootstrap-admin":
        asyncio.run(_bootstrap(args.email, args.display_name))


if __name__ == "__main__":
    main()
