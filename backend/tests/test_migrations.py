from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command


def test_initial_migration_upgrade_and_downgrade_are_reversible(tmp_path):
    database = tmp_path / "disposable-migration.sqlite3"
    engine = create_engine(f"sqlite:///{database}")
    config = Config("alembic.ini")
    expected = {
        "users",
        "roles",
        "permissions",
        "user_roles",
        "role_permissions",
        "environments",
        "targets",
        "campaigns",
        "campaign_tasks",
        "workers",
        "synthetic_accounts",
        "simulated_sessions",
        "test_events",
        "findings",
        "evidence",
        "reports",
        "audit_logs",
        "encryption_key_versions",
        "auth_bootstrap",
        "auth_sessions",
        "totp_credentials",
        "recovery_codes",
        "password_reset_tokens",
    }
    try:
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
            assert expected <= set(inspect(connection).get_table_names())
            command.downgrade(config, "base")
            assert (
                inspect(connection).get_table_names() == ["alembic_version"]
                or not inspect(connection).get_table_names()
            )
    finally:
        engine.dispose()
