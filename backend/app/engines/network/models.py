"""Closed, sanitized network evidence contracts. No host/URL/credential request fields."""

from enum import StrEnum, auto
from typing import Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, StrictInt


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


class NetworkOperation(StrEnum):
    VALIDATE = "validate"
    CONFIGURATION = "configuration"
    EVENTS = "events"


class NetworkScope(ClosedModel):
    user_id: UUID
    environment_id: UUID
    target_id: UUID
    campaign_id: UUID


class AuditRequest(ClosedModel):
    environment_id: UUID
    target_id: UUID
    campaign_id: UUID
    operation: NetworkOperation


class EvidenceContext(ClosedModel):
    evidence_id: UUID = Field(default_factory=uuid4)
    correlation_id: UUID
    environment_id: UUID
    target_id: UUID
    campaign_id: UUID
    synthetic_client_id: UUID
    worker_id: None = None
    timestamp: AwareDatetime
    protocol: Literal["ssh"] = "ssh"


class EnvironmentValidation(ClosedModel):
    context: EvidenceContext
    status: Literal["preflight_validated"] = "preflight_validated"
    limitations: tuple[str, ...] = (
        "Local preflight only; no remote authentication was attempted.",
    )


class SshConfigurationSnapshot(ClosedModel):
    schema_version: Literal[1]
    password_authentication: StrictBool
    keyboard_interactive_authentication: StrictBool
    permit_root_login: StrictBool
    public_key_authentication: StrictBool
    public_key_required: StrictBool
    forwarding_disabled: StrictBool
    permit_tty: StrictBool
    max_auth_tries: StrictInt = Field(ge=1, le=100)
    max_sessions: StrictInt = Field(ge=1, le=100)


class Control(StrEnum):
    PASSWORD_DISABLED = auto()
    INTERACTIVE_DISABLED = auto()
    ROOT_DISABLED = auto()
    PUBLIC_KEY_REQUIRED = auto()
    FORWARDING_DISABLED = auto()
    TTY_DISABLED = auto()
    SINGLE_AUTH_TRY = auto()
    SINGLE_SESSION = auto()


class ConfigurationCheck(ClosedModel):
    control: Control
    observed: bool


class ConfigurationInspection(ClosedModel):
    context: EvidenceContext
    configuration: SshConfigurationSnapshot
    checks: tuple[ConfigurationCheck, ...]
    limitations: tuple[str, ...] = (
        "Target-reported effective configuration for the fixed synthetic account only.",
        "No password attempts, attack resistance, other accounts or production were tested.",
    )


class SecurityEventType(StrEnum):
    AUTH_ACCEPTED = "public_key_authentication_accepted"
    AUTH_REJECTED = "public_key_authentication_rejected"
    SESSION_OPENED = "session_opened"
    SESSION_CLOSED = "session_closed"


class SecurityEventCount(ClosedModel):
    event_type: SecurityEventType
    count: StrictInt = Field(ge=0, le=1000000)


class SecurityEventSnapshot(ClosedModel):
    schema_version: Literal[1]
    accepted: StrictInt = Field(ge=0, le=1000000)
    rejected: StrictInt = Field(ge=0, le=1000000)
    opened: StrictInt = Field(ge=0, le=1000000)
    closed: StrictInt = Field(ge=0, le=1000000)
    scanned_bytes: StrictInt = Field(ge=0, le=65536)


class SecurityEventBatch(ClosedModel):
    context: EvidenceContext
    events: tuple[SecurityEventCount, ...]
    scanned_bytes: int = Field(ge=0, le=65536)
    limitations: tuple[str, ...] = (
        "Aggregate counts from at most the last 65536 bytes of this synthetic service log.",
        "Partial lines, duplicates across collections, rotation and omissions are possible.",
        "Collection authenticates once and may itself contribute to these counts.",
    )
