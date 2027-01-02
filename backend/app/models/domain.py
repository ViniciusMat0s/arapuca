"""Domain persistence models. Credentials and evidence payloads are never stored here."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Uuid

from app.models.base import Base, CreatedAtMixin


class Environment(CreatedAtMixin, Base):
    __tablename__ = "environments"
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    owner_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'active'"))
    web_request_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    web_next_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    network_request_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    network_next_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (
        UniqueConstraint("owner_user_id", "name", name="uq_environments_owner_name"),
        CheckConstraint("status IN ('active', 'disabled')", name="environment_status"),
    )
    targets: Mapped[list[Target]] = relationship(back_populates="environment")


class Target(CreatedAtMixin, Base):
    __tablename__ = "targets"
    __table_args__ = (
        UniqueConstraint("environment_id", "host", "port", name="uq_targets_environment_host_port"),
        CheckConstraint("port BETWEEN 1 AND 65535", name="target_port"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    environment_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("environments.id"), nullable=False
    )
    host: Mapped[str] = mapped_column(String(253), nullable=False)
    port: Mapped[int] = mapped_column(Integer, nullable=False)
    authorization_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    profile_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    protocol: Mapped[str] = mapped_column(String(8), nullable=False, server_default=text("'http'"))
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    environment: Mapped[Environment] = relationship(back_populates="targets")
    campaigns: Mapped[list[Campaign]] = relationship(back_populates="target")


class Campaign(CreatedAtMixin, Base):
    __tablename__ = "campaigns"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'queued', 'running', 'completed', 'cancelled', 'failed')",
            name="campaign_status",
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    target_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("targets.id"), nullable=False
    )
    created_by_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'draft'"))
    probe_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    lab_authorized: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    target: Mapped[Target] = relationship(back_populates="campaigns")
    tasks: Mapped[list[CampaignTask]] = relationship(back_populates="campaign")


class Worker(CreatedAtMixin, Base):
    __tablename__ = "workers"
    __table_args__ = (
        UniqueConstraint("worker_key", name="uq_workers_worker_key"),
        CheckConstraint("status IN ('active', 'disabled')", name="worker_status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    worker_key: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'active'"))
    tasks: Mapped[list[CampaignTask]] = relationship(back_populates="worker")


class CampaignTask(CreatedAtMixin, Base):
    __tablename__ = "campaign_tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'cancelled', 'failed')",
            name="task_status",
        ),
        CheckConstraint("attempt_count >= 0", name="task_attempt_count"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("campaigns.id"), nullable=False
    )
    worker_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("workers.id"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'queued'"))
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    campaign: Mapped[Campaign] = relationship(back_populates="tasks")
    worker: Mapped[Worker | None] = relationship(back_populates="tasks")


class SyntheticAccount(CreatedAtMixin, Base):
    __tablename__ = "synthetic_accounts"
    __table_args__ = (
        UniqueConstraint("target_id", "username", name="uq_synthetic_accounts_target_username"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    target_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("targets.id"), nullable=False
    )
    username: Mapped[str] = mapped_column(String(160), nullable=False)
    credential_hash: Mapped[str] = mapped_column(String(512), nullable=False)


class SimulatedSession(CreatedAtMixin, Base):
    __tablename__ = "simulated_sessions"
    __table_args__ = (Index("ix_simulated_sessions_expires_at", "expires_at"),)
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    account_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("synthetic_accounts.id"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TestEvent(CreatedAtMixin, Base):
    __tablename__ = "test_events"
    __table_args__ = (Index("ix_test_events_campaign_created", "campaign_id", "created_at"),)
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("campaigns.id"), nullable=False
    )
    task_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("campaign_tasks.id"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    sanitized_metadata: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=dict
    )


class Finding(CreatedAtMixin, Base):
    __tablename__ = "findings"
    __table_args__ = (
        CheckConstraint(
            "severity IN ('info', 'low', 'medium', 'high', 'critical')", name="finding_severity"
        ),
        Index("ix_findings_campaign_status", "campaign_id", "status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("campaigns.id"), nullable=False
    )
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'open'"))
    summary: Mapped[str] = mapped_column(String(500), nullable=False)


class Evidence(CreatedAtMixin, Base):
    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint(
            "(finding_id IS NOT NULL) <> (event_id IS NOT NULL)", name="evidence_single_parent"
        ),
        CheckConstraint("byte_size >= 0", name="evidence_byte_size"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    finding_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("findings.id"), nullable=True
    )
    event_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("test_events.id"), nullable=True
    )
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)


class Report(CreatedAtMixin, Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint("status IN ('queued', 'ready', 'failed')", name="report_status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    campaign_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("campaigns.id"), nullable=False
    )
    created_by_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'queued'"))
    storage_key: Mapped[str | None] = mapped_column(String(512), nullable=True)


class AuditLog(CreatedAtMixin, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_resource_created", "resource_type", "resource_id", "created_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    actor_user_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    outcome: Mapped[str] = mapped_column(String(24), nullable=False)


class EncryptionKeyVersion(CreatedAtMixin, Base):
    __tablename__ = "encryption_key_versions"
    __table_args__ = (
        UniqueConstraint("key_name", "version", name="uq_encryption_key_versions_name_version"),
        CheckConstraint("version > 0", name="key_version_positive"),
        CheckConstraint("status IN ('pending', 'active', 'retired')", name="key_version_status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    key_name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_reference: Mapped[str] = mapped_column(String(512), nullable=False)


Index("ix_campaigns_target_created", Campaign.target_id, Campaign.created_at)
Index("ix_campaign_tasks_campaign_status", CampaignTask.campaign_id, CampaignTask.status)
Index("ix_synthetic_accounts_target", SyntheticAccount.target_id)
