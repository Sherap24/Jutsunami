"""Effect registry: move id -> factory. New effects register without touching recognition."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .config import VfxConfig
from .events import EffectEvent

if TYPE_CHECKING:
    from .effects.base import Effect
    from .manager import EffectServices

Factory = Callable[[EffectEvent, VfxConfig, "EffectServices", float], "Effect | None"]


@dataclass
class EffectRegistry:
    factories: dict[str, Factory]

    def __init__(self) -> None:
        self.factories = {}

    def register(self, move_id: str, factory: Factory) -> None:
        self.factories[move_id] = factory

    def create(self, event: EffectEvent, config: VfxConfig, services: EffectServices,
               now: float) -> Effect | None:
        factory = self.factories.get(event.move_id)
        return None if factory is None else factory(event, config, services, now)


def default_registry() -> EffectRegistry:
    from .effects.gear_second import make_gear_second
    from .effects.hand_jutsu import make_chidori, make_rasengan
    from .effects.kamehameha import make_kamehameha
    from .effects.shadow_clone_factory import make_shadow_clone
    from .effects.unlimited_void import make_unlimited_void

    registry = EffectRegistry()
    registry.register("shadow_clone", make_shadow_clone)
    registry.register("kamehameha", make_kamehameha)
    registry.register("unlimited_void", make_unlimited_void)
    registry.register("gear_second", make_gear_second)
    registry.register("rasengan", make_rasengan)
    registry.register("chidori", make_chidori)
    return registry
