"""Conservative correlated classification; HTTP 429 alone proves no efficacy."""

from app.engines.web.models import Analysis, ProtectionState, Scenario, WebEvent

LIMITATIONS = (
    "Applies only to these benign observations, this synthetic client and this approved target.",
    "No credential attempts, attack resistance, other clients or production efficacy were tested.",
    "Response signals are target claims; upstream throttling and false positives remain possible.",
)


def analyze(events: tuple[WebEvent, ...]) -> Analysis:
    state = ProtectionState.INCONCLUSIVE
    confidence = 0.15
    explanation = "Insufficient or incomplete observations; no efficacy conclusion."
    ids = tuple(event.event_id for event in events)
    if events:
        first = events[0]
        scopes = {
            (e.campaign_id, e.environment_id, e.target_id, e.synthetic_client_id) for e in events
        }
        chronological = all(
            a.timestamp <= b.timestamp for a, b in zip(events, events[1:], strict=False)
        )
        duration = (events[-1].timestamp - first.timestamp).total_seconds()
        if (
            len(scopes) != 1
            or len(set(ids)) != len(ids)
            or not chronological
            or duration > 300
            or any(e.failure for e in events)
        ):
            explanation = (
                "Scope mismatch, stale, unordered or failed observations prevent comparison."
            )
        else:
            responses = [e.response for e in events if e.response is not None]
            limited = [r for r in responses if r.status == 429]
            signals = [
                r
                for r in limited
                if r.retry_after_seconds is not None and r.protection_signaled is True
            ]
            if signals:
                state, confidence = ProtectionState.PROTECTION_OBSERVED, 0.6
                explanation = (
                    "A throttling response and explicit bounded policy signals were observed."
                )
            elif not limited and all(200 <= r.status < 300 for r in responses):
                state, confidence = ProtectionState.PROTECTION_NOT_OBSERVED, 0.35
                explanation = "No protection signal was observed in this low-volume benign sample."
                if any(r.protection_signaled is True for r in responses):
                    state, confidence = ProtectionState.PROTECTION_OBSERVED, 0.45
                    explanation = (
                        "The target reported a protection signal; enforcement was not established."
                    )
            # A known fixture can demonstrate consistent denial, never generalize to live apps.
            controls = [
                e
                for e in events
                if e.scenario == Scenario.CONTROL and e.response and e.response.status == 200
            ]
            tests = [e for e in events if e.scenario == Scenario.LIMITED and e.response]
            if controls and len(tests) >= 2 and controls[0].timestamp < tests[0].timestamp:
                denied = [
                    e
                    for e in tests
                    if e.response
                    and e.response.status == 429
                    and e.response.authenticated is False
                    and e.response.protection_signaled is True
                    and e.response.retry_after_seconds is not None
                    and e.response.rate_limit_remaining == 0
                ]
                if (
                    len(denied) == len(tests)
                    and (tests[-1].timestamp - tests[0].timestamp).total_seconds() >= 1
                    and controls[-1].timestamp > tests[-1].timestamp
                ):
                    state, confidence = ProtectionState.PROTECTION_EFFECTIVE_IN_TEST, 0.8
                    explanation = (
                        "The predefined fixture control succeeded and repeated scoped "
                        "policy checks denied access."
                    )
                elif denied and any(e.response and e.response.authenticated is True for e in tests):
                    state, confidence = ProtectionState.PROTECTION_INSUFFICIENT, 0.7
                    explanation = (
                        "Correlated fixture checks reported both protection "
                        "and authenticated access."
                    )
    return Analysis(
        state=state,
        confidence=confidence,
        explanation=explanation,
        evidence_ids=ids,
        limitations=LIMITATIONS,
    )
