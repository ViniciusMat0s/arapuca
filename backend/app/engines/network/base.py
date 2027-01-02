"""Adapters know IDs and injected capabilities, never a database or an orchestrator."""

from abc import ABC, abstractmethod
from typing import Protocol

from pydantic import Field

from app.engines.network.models import (
    ClosedModel,
    ConfigurationInspection,
    EnvironmentValidation,
    NetworkOperation,
    NetworkScope,
    SecurityEventBatch,
)
from app.services.lab_policy import TargetProfile


class NetworkGrant(ClosedModel):
    scope: NetworkScope
    profile: TargetProfile
    timeout_seconds: float = Field(ge=0.1, le=5)
    max_response_bytes: int = Field(ge=64, le=16384)


class NetworkAccess(Protocol):
    """Trusted backend capability; deny by domain error. Never accept a caller's destination.

    authorize() rechecks current registration/ownership/permissions/campaign/profile.
    reserve() repeats authorization and atomically spends durable rate/volume budget
    before one connection. Failures spend budget; no method retries authentication.
    """

    async def authorize(self, scope: NetworkScope) -> NetworkGrant: ...

    async def reserve(self, scope: NetworkScope) -> NetworkGrant: ...


class NetworkAuditAdapter(ABC):
    """One scoped client. All methods may raise NetworkAuditError or CancelledError.

    Validation is a local preflight, not remote authentication. Configuration/events
    each open at most one authenticated connection, execute one fixed read-only
    operation, close it, and return only typed sanitized evidence. Auth failure is
    terminal for that adapter instance. close() is idempotent and prevents new work.
    Callers must await close() in finally, including on cancellation or error.
    """

    @abstractmethod
    async def validate_environment(self) -> EnvironmentValidation: ...

    @abstractmethod
    async def inspect_configuration(self) -> ConfigurationInspection: ...

    @abstractmethod
    async def collect_security_events(self) -> SecurityEventBatch: ...

    @abstractmethod
    async def close(self) -> None: ...


COMMANDS = {
    NetworkOperation.CONFIGURATION: "authlab-inspect-v1 configuration",
    NetworkOperation.EVENTS: "authlab-inspect-v1 events",
}
