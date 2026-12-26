"""Persistence metadata foundation tests."""

from app.models import Base


def test_declarative_base_exposes_metadata() -> None:
    assert {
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
    } <= set(Base.metadata.tables)
