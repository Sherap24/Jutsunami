"""Recognition-to-renderer event interface: recognition emits events, effects respond."""

from __future__ import annotations

from dataclasses import dataclass

from ..domain import AppState, Decision


@dataclass(frozen=True)
class EffectEvent:
    kind: str  # "charging" (pre-activation hint) or "activated"
    move_id: str
    timestamp_s: float
    stage: str | None = None
    score: float = 0.0


def event_from_decision(decision: Decision, timestamp_s: float) -> EffectEvent | None:
    """Translate a gate decision into at most one effect event; never changes recognition."""
    candidate = decision.candidate
    if decision.state == AppState.ACTIVATED and decision.activated is not None:
        stage = candidate.stage if candidate else None
        score = candidate.score if candidate else 0.0
        return EffectEvent("activated", decision.activated.id, timestamp_s, stage, score)
    if (
        decision.state == AppState.RECOGNIZING
        and candidate is not None
        and candidate.move_id == "kamehameha"
        and candidate.stage == "charge"
    ):
        return EffectEvent("charging", "kamehameha", timestamp_s, "charge", candidate.score)
    return None
