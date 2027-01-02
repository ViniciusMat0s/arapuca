"""Only typed, allowlisted evidence crosses the persistence boundary."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.engines.web.models import (
    Failure,
    ObservationResult,
    SafeResponse,
    Scenario,
    Scope,
    WebEvent,
)
from app.engines.web.policy_analyzer import analyze
from app.models import TestEvent


def collect(
    scope: Scope,
    client_id: UUID,
    scenario: Scenario,
    *,
    response: SafeResponse | None = None,
    failure: Failure | None = None,
    correlation_id: UUID | None = None,
) -> WebEvent:
    if (response is None) == (failure is None):
        raise ValueError("Exactly one normalized outcome required")
    return WebEvent(
        correlation_id=correlation_id or uuid4(),
        campaign_id=scope.campaign_id,
        environment_id=scope.environment_id,
        target_id=scope.target_id,
        synthetic_client_id=client_id,
        timestamp=datetime.now(UTC),
        scenario=scenario,
        response=response,
        failure=failure,
    )


async def persist(
    db: AsyncSession,
    event: WebEvent,
    history: tuple[WebEvent, ...] = (),
) -> ObservationResult:
    # Reparse serialized data at the boundary; no arbitrary dict/raw evidence API.
    safe = WebEvent.model_validate_json(event.model_dump_json())
    result = ObservationResult(event=safe, analysis=analyze((*history, safe)))
    db.add(
        TestEvent(
            id=safe.event_id,
            campaign_id=safe.campaign_id,
            event_type="authentication_policy_observed",
            sanitized_metadata=result.model_dump(mode="json"),
        )
    )
    await db.commit()
    return result
