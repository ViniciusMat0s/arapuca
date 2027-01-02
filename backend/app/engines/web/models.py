"""Closed contracts: callers supply IDs and scenario names, never destinations."""

from enum import StrEnum
from typing import Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class ClosedModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Scenario(StrEnum):
    LANDING = "landing"
    SESSION = "session"
    CONTROL = "control"
    LIMITED = "limited"
    SENSITIVE = "sensitive"
    SLOW = "slow"
    LARGE = "large"
    REDIRECT = "redirect"


# Fixture paths are enabled only by an operator profile, never supplied by a user.
PATHS = {
    Scenario.LANDING: "/",
    Scenario.SESSION: "/rest/user/whoami",
    Scenario.CONTROL: "/__authlab__/control",
    Scenario.LIMITED: "/__authlab__/limited",
    Scenario.SENSITIVE: "/__authlab__/sensitive",
    Scenario.SLOW: "/__authlab__/slow",
    Scenario.LARGE: "/__authlab__/large",
    Scenario.REDIRECT: "/__authlab__/redirect",
}


class Scope(ClosedModel):
    user_id: UUID
    environment_id: UUID
    target_id: UUID
    campaign_id: UUID


class ObservationRequest(ClosedModel):
    environment_id: UUID
    target_id: UUID
    campaign_id: UUID
    synthetic_client_id: UUID
    scenario: Scenario = Scenario.LANDING


class SessionRequest(ClosedModel):
    environment_id: UUID
    target_id: UUID
    campaign_id: UUID


class SafeResponse(ClosedModel):
    status: int = Field(ge=200, le=599)
    received_bytes: int = Field(ge=0, le=65536)
    media_type: Literal["json", "html", "text", "other"]
    retry_after_seconds: int | None = Field(default=None, ge=0, le=3600)
    rate_limit_remaining: int | None = Field(default=None, ge=0, le=1000000)
    json_kind: Literal["not_json", "object", "array", "scalar", "invalid"]
    json_members: int = Field(default=0, ge=0, le=128)
    session_cookie_observed: bool = False
    authenticated: bool | None = None
    protection_signaled: bool | None = None


class Failure(StrEnum):
    TIMEOUT = "timeout"
    TOO_LARGE = "response_limit"
    REDIRECT = "redirect_denied"
    DESTINATION = "destination_denied"
    PROTOCOL = "protocol_error"
    SESSION = "session_unavailable"
    AUTHORIZATION = "authorization_or_budget_denied"


class ProtectionState(StrEnum):
    PROTECTION_NOT_OBSERVED = "PROTECTION_NOT_OBSERVED"
    PROTECTION_OBSERVED = "PROTECTION_OBSERVED"
    PROTECTION_INSUFFICIENT = "PROTECTION_INSUFFICIENT"
    PROTECTION_EFFECTIVE_IN_TEST = "PROTECTION_EFFECTIVE_IN_TEST"
    INCONCLUSIVE = "INCONCLUSIVE"


class WebEvent(ClosedModel):
    event_id: UUID = Field(default_factory=uuid4)
    correlation_id: UUID
    campaign_id: UUID
    environment_id: UUID
    target_id: UUID
    worker_id: UUID | None = None  # no worker exists in this phase
    synthetic_client_id: UUID
    timestamp: AwareDatetime
    scenario: Scenario
    response: SafeResponse | None = None
    failure: Failure | None = None


class Analysis(ClosedModel):
    state: ProtectionState
    confidence: float = Field(ge=0, le=1)
    explanation: str
    evidence_ids: tuple[UUID, ...]
    limitations: tuple[str, ...]


class ObservationResult(ClosedModel):
    event: WebEvent
    analysis: Analysis
