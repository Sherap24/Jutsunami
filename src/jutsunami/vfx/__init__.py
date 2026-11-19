"""Modular visual-effects subsystem: recognition emits events, the effects engine responds."""

from .config import VfxConfig
from .events import EffectEvent, event_from_decision
from .manager import EffectManager

__all__ = ["EffectEvent", "EffectManager", "VfxConfig", "event_from_decision"]
