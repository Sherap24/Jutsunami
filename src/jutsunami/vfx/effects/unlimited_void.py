"""Unlimited Void-inspired effect: expanding darkened field with abstract particles, user kept visible."""

from __future__ import annotations

import math
from functools import lru_cache

import cv2
import numpy as np

from ..compositing import GlowCanvas, ease_out, envelope, multiply_map
from ..config import VfxConfig
from ..context import NOSE, EffectContext
from .base import Effect

VIOLET, PINK, WHITE = (230, 80, 210), (255, 140, 255), (255, 235, 255)


@lru_cache(maxsize=8)
def _grid(sw: int, sh: int, width: int, height: int):
    xx = (np.arange(sw, dtype=np.float32) + 0.5) * (width / sw)
    yy = (np.arange(sh, dtype=np.float32) + 0.5) * (height / sh)
    return np.meshgrid(xx, yy)


class UnlimitedVoidEffect(Effect):
    move_id = "unlimited_void"

    def __init__(self, config: VfxConfig, started_at: float, seed: int = 0) -> None:
        super().__init__(config, started_at)
        rng = np.random.default_rng(seed + 31)
        n = max(30, int(140 * config.particle_scale))
        self._stars = rng.random((n, 5)).astype(np.float32)  # x, y, depth, phase, speed
        self._focus: tuple[float, float] | None = None
        self._bbox: tuple[float, float, float, float] | None = None

    def finished(self, now: float) -> bool:
        return self.age(now) >= self.config.void_duration_s or self.retired_done(now)

    def _update_anchors(self, ctx: EffectContext) -> None:
        nose = ctx.pose_point(NOSE, 0.5)
        hands = ctx.hand_centers()
        if nose:
            self._focus = nose
        elif hands:
            self._focus = hands[0]
        box = ctx.person_bbox()
        if box:
            self._bbox = box

    def render(self, frame: np.ndarray, ctx: EffectContext) -> None:
        cfg = self.config
        self._update_anchors(ctx)
        t = ctx.now - self.started_at
        env = envelope(t, 0.4, cfg.void_duration_s, 0.8) * self.retire_factor(ctx.now)
        if env <= 0.0:
            return
        w, h = ctx.width, ctx.height
        fx, fy = self._focus if self._focus else (w / 2, h / 2)  # no landmarks yet: frame center
        max_r = math.hypot(w, h)
        radius = ease_out(t / 0.9) * max_r
        sw, sh = max(8, w // 4), max(8, h // 4)
        xx, yy = _grid(sw, sh, w, h)
        dist = np.hypot(xx - fx, yy - fy)
        inside = np.clip((radius - dist) / (0.15 * max_r), 0.0, 1.0)
        dark = cfg.void_darkness * env * inside
        if self._bbox is not None:  # keep the user visible: soft ellipse around the live person box
            bx0, by0, bx1, by1 = self._bbox
            cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
            ax, ay = max((bx1 - bx0) * 0.62, 8.0), max((by1 - by0) * 0.62, 8.0)
            e = np.hypot((xx - cx) / ax, (yy - cy) / ay)
            u = np.clip(1.3 - e, 0.0, 1.0)
            protect = u * u * (3 - 2 * u) * cfg.void_user_visibility
        else:  # unknown user position: be conservative
            dark = dark * 0.7
            protect = 0.0
        factor = 1.0 - dark * (1.0 - protect)
        multiply_map(frame, (factor * 255.0).astype(np.uint8))
        tint_small = (dark * (1.0 - protect))[:, :, None] * np.array((110, 20, 100), np.float32)
        tint = cv2.resize(np.clip(tint_small, 0, 255).astype(np.uint8), (w, h),
                          interpolation=cv2.INTER_LINEAR)
        cv2.add(frame, tint, dst=frame)

        canvas = GlowCanvas((0, 0, w, h), cfg.glow_scale)
        unit = ctx.min_dim
        if radius < max_r:  # expanding field front
            canvas.circle((fx, fy), radius, VIOLET, max(1.0, 0.012 * unit))
            canvas.circle((fx, fy), radius * 0.965, PINK, max(1.0, 0.004 * unit))
        for k in range(3):  # concentric spatial rings
            rr = radius * (0.2 + ((t * 0.25 + k / 3.0) % 1.0) * 0.75)
            canvas.ellipse((fx, fy), (rr, rr * 0.55), VIOLET, max(1.0, 0.003 * unit))
        for x, y, z, phase, speed in self._stars:  # parallax stars, only inside the field
            px = ((x + t * 0.02 * (0.3 + z)) % 1.0) * w
            py = ((y - t * 0.03 * (0.3 + z)) % 1.0) * h
            if math.hypot(px - fx, py - fy) > radius:
                continue
            b = 0.55 + 0.45 * math.sin(t * (2.0 + 3.0 * speed) + phase * math.tau)
            color = tuple(int(c * b) for c in WHITE)
            canvas.circle((px, py), max(1.0, (0.8 + 2.4 * z) * unit / 480), color)
        for k in range(18 if cfg.quality == "full" else 8):  # radial data streaks drifting outward
            ang = k / 18.0 * math.tau + 0.3 * k
            rho = ((k * 0.37 + t * 0.35) % 1.0) * min(radius, max_r)
            a = (fx + math.cos(ang) * rho, fy + math.sin(ang) * rho)
            b = (fx + math.cos(ang) * (rho + 0.05 * max_r), fy + math.sin(ang) * (rho + 0.05 * max_r))
            canvas.line(a, b, PINK, max(1.0, 0.003 * unit))
        canvas.composite(frame, sigma=0.008 * unit, core_gain=0.9, glow_gain=0.8,
                         master=env * cfg.intensity)


def make_unlimited_void(event, config: VfxConfig, services, now: float):
    return UnlimitedVoidEffect(config, now, config.seed) if event.kind == "activated" else None
