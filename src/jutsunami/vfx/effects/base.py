"""Effect lifecycle interface."""

from __future__ import annotations

import numpy as np

from ..config import VfxConfig
from ..context import EffectContext
from ..events import EffectEvent


class Effect:
    """An animation spawned by an EffectEvent; time comes from frame timestamps, not frame counts."""

    move_id = ""
    label: str | None = None  # set for degraded/fallback states so they are never silent

    def __init__(self, config: VfxConfig, started_at: float) -> None:
        self.config = config
        self.started_at = started_at
        self.retired_at: float | None = None

    def age(self, now: float) -> float:
        return now - self.started_at

    def on_event(self, event: EffectEvent, now: float) -> bool:
        """Return True if this live effect consumed the event (so no new effect is spawned)."""
        return False

    def retire(self, now: float) -> None:
        """Begin a fast fade-out because a newer activation replaced this effect."""
        if self.retired_at is None:
            self.retired_at = now

    def retire_factor(self, now: float, duration: float = 0.3) -> float:
        if self.retired_at is None:
            return 1.0
        return max(0.0, 1.0 - (now - self.retired_at) / duration)

    def retired_done(self, now: float, duration: float = 0.3) -> bool:
        return self.retired_at is not None and now - self.retired_at >= duration

    def update(self, ctx: EffectContext) -> None:
        pass

    def render(self, frame: np.ndarray, ctx: EffectContext) -> None:
        raise NotImplementedError

    def finished(self, now: float) -> bool:
        raise NotImplementedError
