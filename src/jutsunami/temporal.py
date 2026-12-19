"""Temporal smoothing, sequence validation, cooldown, and unknown rejection."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .domain import AppState, Decision, Evidence
from .moves import MOVES


@dataclass(frozen=True)
class TemporalConfig:
    min_score: float = 0.72
    activation_frames: int = 6
    window_frames: int = 8
    margin: float = 0.08
    cooldown_s: float = 2.0  # before the same move can fire again
    global_cooldown_s: float = 0.6  # before any move can fire (lets jutsus be chained quickly)
    sequence_timeout_s: float = 3.0


class TemporalGate:
    """Requires stable evidence and a winner margin; validates dynamic stage order."""

    def __init__(self, config: TemporalConfig | None = None) -> None:
        self.config = config or TemporalConfig()
        self._history: deque[tuple[float, list[Evidence]]] = deque(maxlen=self.config.window_frames)
        self._cooldown_until = 0.0
        self._move_cooldown: dict[str, float] = {}
        self._charge_at: float | None = None

    def reset(self) -> None:
        self._history.clear()
        self._cooldown_until = 0.0
        self._move_cooldown.clear()
        self._charge_at = None

    def update(
        self,
        timestamp_s: float,
        evidence: list[Evidence],
        enabled: bool = True,
    ) -> Decision:
        if not enabled:
            self._history.clear()
            return Decision(AppState.PAUSED, message="Recognition paused")
        valid = [item for item in evidence if item.score >= self.config.min_score]
        ambiguous = len(valid) > 1 and valid[0].score - valid[1].score < self.config.margin
        winner = [] if ambiguous else valid[:1]
        if timestamp_s < self._cooldown_until:
            # A charge made while cooling down still counts, so a second Kamehameha does not
            # require waiting before starting to charge.
            self._track_sequence(timestamp_s, winner)
            return Decision(AppState.COOLDOWN, message="Cooldown")

        self._track_sequence(timestamp_s, winner)
        self._history.append((timestamp_s, winner))
        if not valid:
            return Decision(AppState.READY, message="No recognized gesture")

        top = valid[0]
        if ambiguous:
            return Decision(AppState.RECOGNIZING, top, message="Ambiguous gesture")
        if top.move_id == "kamehameha" and top.stage != "release":
            return Decision(AppState.RECOGNIZING, top, message="Charge detected; extend centrally")
        if top.move_id == "kamehameha" and not self._sequence_ready(timestamp_s):
            return Decision(AppState.RECOGNIZING, top, message="Release needs a recent charge")

        if timestamp_s < self._move_cooldown.get(top.move_id, 0.0):
            self._history.clear()  # a held pose needs fresh stable frames after its cooldown
            return Decision(AppState.COOLDOWN, top, message="Cooldown")

        stable = self._stable_count(top.move_id, top.stage)
        if stable < self.config.activation_frames:
            return Decision(
                AppState.RECOGNIZING,
                top,
                message=f"Hold steady {stable}/{self.config.activation_frames}",
            )
        move = MOVES[top.move_id]
        self._cooldown_until = timestamp_s + self.config.global_cooldown_s
        self._move_cooldown[top.move_id] = timestamp_s + self.config.cooldown_s
        self._history.clear()
        if top.move_id == "kamehameha":
            self._charge_at = None
        return Decision(AppState.ACTIVATED, top, move, f"{move.name} activated")

    def _track_sequence(self, timestamp_s: float, evidence: list[Evidence]) -> None:
        for item in evidence:
            if item.move_id == "kamehameha" and item.stage == "charge":
                self._charge_at = timestamp_s
        expired = (
            self._charge_at is not None
            and timestamp_s - self._charge_at > self.config.sequence_timeout_s
        )
        if expired:
            self._charge_at = None

    def _sequence_ready(self, timestamp_s: float) -> bool:
        return (
            self._charge_at is not None
            and timestamp_s - self._charge_at <= self.config.sequence_timeout_s
        )

    def _stable_count(self, move_id: str, stage: str | None) -> int:
        count = 0
        for _, frame in reversed(self._history):
            if any(item.move_id == move_id and item.stage == stage for item in frame):
                count += 1
            else:
                break
        return count

