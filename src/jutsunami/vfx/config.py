"""Configurable VFX parameters (durations, intensities, quality)."""

from __future__ import annotations

from dataclasses import dataclass, replace

QUALITY_LEVELS = ("off", "low", "full")
ALL_EFFECTS = frozenset({"shadow_clone", "kamehameha", "unlimited_void", "gear_second",
                         "rasengan", "chidori"})


@dataclass(frozen=True)
class VfxConfig:
    quality: str = "full"  # "off" disables all effects; "low" trims particles and glow resolution
    intensity: float = 1.0  # global multiplier for effect opacity/brightness
    enabled_effects: frozenset[str] = ALL_EFFECTS
    respawn_cooldown_s: float = 0.4  # minimum time between spawns of the same effect
    seed: int = 7

    # Shadow Clone
    clone_count: int = 2
    clone_hold_s: float = 10.0
    clone_live: bool = True  # clones mirror the user's current movement (needs segmentation)
    clone_live_max_age_s: float = 0.5  # older live frames fall back to the captured snapshot
    clone_fade_in_s: float = 0.7
    clone_fade_out_s: float = 0.9
    clone_scale: float = 0.92
    clone_min_scale: float = 0.55
    clone_max_overlap: float = 0.12
    clone_gap_frac: float = 0.03
    clone_opacity: float = 0.95
    capture_lookback_s: float = 0.8
    buffer_interval_s: float = 0.1
    buffer_max_frames: int = 10
    segmentation: bool = True
    segmentation_timeout_s: float = 2.0
    min_mask_area: float = 0.04
    max_mask_area: float = 0.85
    min_mask_confidence: float = 0.70
    fallback_banner_s: float = 2.0

    # Rasengan / Chidori (held while the hand keeps the pose)
    hand_jutsu_max_s: float = 20.0
    hand_jutsu_grace_s: float = 0.35  # pose may drop out this long before the effect fades
    rasengan_throw_speed: float = 1.4  # hand speed (frame heights per second) that throws it
    rasengan_flight_speed: float = 1.6  # thrown sphere speed (frame heights per second)

    # Kamehameha
    kamehameha_beam_s: float = 1.6
    kamehameha_charge_timeout_s: float = 0.4

    # Unlimited Void
    void_duration_s: float = 3.5
    void_darkness: float = 0.7
    void_user_visibility: float = 0.8

    # Gear Second
    gear_duration_s: float = 3.0

    def __post_init__(self) -> None:
        if self.quality not in QUALITY_LEVELS:
            raise ValueError(f"quality must be one of {QUALITY_LEVELS}, got {self.quality!r}")
        if not 0 < self.clone_min_scale <= self.clone_scale <= 1.5:
            raise ValueError("require 0 < clone_min_scale <= clone_scale <= 1.5")
        if self.clone_count < 1 or self.clone_count > 2:
            raise ValueError("clone_count must be 1 or 2")

    @property
    def active(self) -> bool:
        return self.quality != "off"

    @property
    def particle_scale(self) -> float:
        return 1.0 if self.quality == "full" else 0.4

    @property
    def glow_scale(self) -> float:
        return 0.5 if self.quality == "full" else 0.25

    def with_quality(self, quality: str) -> VfxConfig:
        return replace(self, quality=quality)

    def cycle_quality(self) -> VfxConfig:
        order = ("full", "low", "off")
        return self.with_quality(order[(order.index(self.quality) + 1) % len(order)])
