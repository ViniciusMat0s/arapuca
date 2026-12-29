"""Database connection helpers that keep mounted passwords out of connection URLs."""

from app.core.config import Settings


def database_connect_args(settings: Settings) -> dict[str, object]:
    """Read an optional mounted PostgreSQL password without exposing it as an env value."""
    if settings.database_password_file is None:
        return {}
    try:
        password = settings.database_password_file.read_text(encoding="utf-8").rstrip("\r\n")
    except (OSError, UnicodeError):
        raise RuntimeError("AUTHLAB_DATABASE_PASSWORD_FILE is unavailable") from None
    if not password or "\r" in password or "\n" in password:
        raise RuntimeError("AUTHLAB_DATABASE_PASSWORD_FILE is invalid")
    return {"password": password}
