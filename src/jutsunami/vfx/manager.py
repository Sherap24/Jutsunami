"""Effect manager: frame buffer, event dispatch, lifecycle, cooldown, cleanup, fault isolation."""

from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from ..domain import Decision, Observation
from .config import VfxConfig
from .context import EffectContext, LandmarkHistory
from .effects.base import Effect
from .events import EffectEvent, event_from_decision
from .registry import EffectRegistry, default_registry
from .segmentation import LiveFeed, SegmentationService
from .sprites import SpriteSheet, procedural_smoke_sheet

log = logging.getLogger("jutsunami.vfx")


@dataclass
class BufferedFrame:
    t: float
    frame: np.ndarray  # clean copy (no overlays)
    observation: Observation | None


class FrameBuffer:
    """Time-bounded ring of clean frame copies, sampled at buffer_interval_s to bound cost."""

    def __init__(self, config: VfxConfig) -> None:
        self.config = config
        self._items: deque[BufferedFrame] = deque(maxlen=config.buffer_max_frames)
        self._last_push = -1e9

    def maybe_push(self, now: float, frame: np.ndarray, observation: Observation | None) -> bool:
        if self._items and self._items[-1].frame.shape != frame.shape:
            self._items.clear()  # resolution changed: older frames are unusable
        if now - self._last_push < self.config.buffer_interval_s:
            return False
        self._last_push = now
        self._items.append(BufferedFrame(now, frame.copy(), observation))
        return True

    @staticmethod
    def quality(obs: Observation | None) -> float:
        if obs is None:
            return 0.0
        pose = 0.0
        if obs.pose is not None:
            pose = float(np.mean(obs.pose[[0, 11, 12], 3]))
        return pose + 0.15 * min(len(obs.hands), 2)

    def select(self, now: float, lookback_s: float) -> BufferedFrame | None:
        """Best frame in the lookback window: most complete landmarks, ties to the most recent."""
        pool = [i for i in self._items if now - i.t <= lookback_s] or list(self._items)[-1:]
        if not pool:
            return None
        newest = max(i.t for i in pool)
        return max(pool, key=lambda i: (round(self.quality(i.observation), 2), i.t - newest))

    def clear(self) -> None:
        self._items.clear()

    def __len__(self) -> int:
        return len(self._items)


@dataclass
class EffectServices:
    frames: FrameBuffer
    history: LandmarkHistory
    segmentation: SegmentationService | None
    smoke_sheet: SpriteSheet
    live: LiveFeed | None = None


@dataclass
class VfxStats:
    spawned: int = 0
    dropped_errors: int = 0
    last_error: str = ""
    active: list[str] = field(default_factory=list)


class EffectManager:
    def __init__(self, config: VfxConfig | None = None, registry: EffectRegistry | None = None,
                 segmentation: SegmentationService | None = None) -> None:
        self.config = config or VfxConfig()
        self.registry = registry or default_registry()
        self.history = LandmarkHistory()
        self.frames = FrameBuffer(self.config)
        self.segmentation = segmentation
        self.live = LiveFeed(segmentation)
        self.effects: list[Effect] = []
        self.stats = VfxStats()
        self._last_spawn: dict[str, float] = {}
        self._last_render: float | None = None
        self._latest_obs: Observation | None = None

    # -- configuration -------------------------------------------------------------------------
    def set_config(self, config: VfxConfig) -> None:
        self.config = config
        self.frames.config = config
        if not config.active:
            self.reset()

    @property
    def services(self) -> EffectServices:
        return EffectServices(self.frames, self.history, self.segmentation,
                              procedural_smoke_sheet(), self.live)

    # -- per-frame API -------------------------------------------------------------------------
    def observe_frame(self, frame: np.ndarray, observation: Observation | None, now: float) -> None:
        """Call with the clean frame BEFORE any overlay is drawn."""
        if not self.config.active:
            return
        self._latest_obs = observation
        self.history.push(now, observation)
        self.frames.maybe_push(now, frame, observation)
        self.live.offer(frame, observation, now)

    def handle_decision(self, decision: Decision, now: float) -> EffectEvent | None:
        event = event_from_decision(decision, now)
        if event is not None:
            self.dispatch(event, now)
        return event

    def dispatch(self, event: EffectEvent, now: float) -> None:
        cfg = self.config
        if not cfg.active or event.move_id not in cfg.enabled_effects:
            return
        for effect in self.effects:
            if effect.move_id == event.move_id and effect.on_event(event, now):
                return
        if event.kind == "activated":
            if any(e.move_id == event.move_id and e.retired_at is None for e in self.effects):
                return  # still playing (e.g. gesture held past the gate cooldown): no stacking
            if now - self._last_spawn.get(event.move_id, -1e9) < cfg.respawn_cooldown_s:
                return
        try:
            effect = self.registry.create(event, cfg, self.services, now)
        except Exception as exc:  # noqa: BLE001 - effects must never take down the camera loop
            self._record_error(f"spawn {event.move_id}: {exc}")
            return
        if effect is not None:
            self.effects.append(effect)
            self._last_spawn[event.move_id] = now
            self.stats.spawned += 1

    def render(self, frame: np.ndarray, observation: Observation | None, now: float) -> int:
        """Update, draw, and clean up effects on the live frame. Returns active effect count."""
        if not self.config.active:
            return 0
        dt = 0.0 if self._last_render is None else max(now - self._last_render, 0.0)
        self._last_render = now
        self.live.poll()
        ctx = EffectContext(frame.shape[1], frame.shape[0], now, dt, observation, self.history)
        survivors: list[Effect] = []
        # Clones are drawn first; every other effect can then repeat itself on each clone.
        ordered = sorted(self.effects, key=lambda e: e.move_id != "shadow_clone")
        for effect in ordered:
            try:
                if effect.move_id != "shadow_clone":
                    ctx.clone_views = [v for e in ordered if e.move_id == "shadow_clone"
                                       for v in getattr(e, "views", ())]
                effect.update(ctx)
                effect.render(frame, ctx)
                if not effect.finished(now):
                    survivors.append(effect)
            except Exception as exc:  # noqa: BLE001
                self._record_error(f"{effect.move_id}: {exc}")
        self.effects = survivors
        self.stats.active = [e.move_id for e in survivors]
        return len(survivors)

    def labels(self) -> list[str]:
        return [e.label for e in self.effects if e.label]

    def reset(self) -> None:
        self.effects.clear()
        self.frames.clear()
        self.history.clear()
        self._last_spawn.clear()
        self.live.reset()
        self.stats.active = []

    def close(self) -> None:
        if self.segmentation is not None:
            self.segmentation.close()

    def _record_error(self, message: str) -> None:
        self.stats.dropped_errors += 1
        self.stats.last_error = message
        log.warning("effect dropped: %s", message)
