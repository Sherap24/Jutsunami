"""Factory wiring the Shadow Clone effect to captured frames and the segmentation service."""

from __future__ import annotations

from ..config import VfxConfig
from ..events import EffectEvent
from .shadow_clone import ShadowCloneEffect


def make_shadow_clone(event: EffectEvent, config: VfxConfig, services, now: float):
    if event.kind != "activated":
        return None
    entry = services.frames.select(now, config.capture_lookback_s)
    frame = entry.frame if entry is not None else None
    future = None
    if frame is not None and config.segmentation and services.segmentation is not None:
        future = services.segmentation.submit(frame)
    elif frame is not None:
        from concurrent.futures import Future

        from ..segmentation import CutoutFailure

        future = Future()
        future.set_result(CutoutFailure("segmentation disabled"))
    live = getattr(services, "live", None) if config.clone_live and config.segmentation else None
    observation = entry.observation if entry is not None else None
    return ShadowCloneEffect(config, now, frame, future, services.smoke_sheet, config.seed,
                             live=live, captured_observation=observation)
