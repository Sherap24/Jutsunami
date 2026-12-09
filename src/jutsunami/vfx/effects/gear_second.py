"""Gear Second-inspired effect: body-anchored steam, motion trails, and a subtle aura."""

from __future__ import annotations

import math

import numpy as np

from ..compositing import GlowCanvas, envelope
from ..config import VfxConfig
from ..context import (
    L_ELBOW,
    L_HIP,
    L_SHOULDER,
    L_WRIST,
    NOSE,
    R_ELBOW,
    R_HIP,
    R_SHOULDER,
    R_WRIST,
    EffectContext,
)
from ..sprites import SpriteSheet
from .base import Effect
from .smoke import Puff, SmokeField

AURA, TRAIL, TRAIL_CORE = (90, 70, 255), (150, 120, 255), (235, 225, 255)
BONES = ((L_SHOULDER, R_SHOULDER), (L_SHOULDER, L_ELBOW), (L_ELBOW, L_WRIST),
         (R_SHOULDER, R_ELBOW), (R_ELBOW, R_WRIST), (L_SHOULDER, L_HIP), (R_SHOULDER, R_HIP),
         (L_HIP, R_HIP))
EMITTERS = (L_SHOULDER, R_SHOULDER, L_ELBOW, R_ELBOW, L_WRIST, R_WRIST)


class GearSecondEffect(Effect):
    move_id = "gear_second"

    def __init__(self, config: VfxConfig, started_at: float, sheet: SpriteSheet, seed: int = 0):
        super().__init__(config, started_at)
        self._smoke = SmokeField(sheet)
        self._rng = np.random.default_rng(seed + 5)
        self._acc = 0.0

    def finished(self, now: float) -> bool:
        return self.age(now) >= self.config.gear_duration_s or self.retired_done(now)

    def _emitters(self, ctx: EffectContext) -> list[tuple[float, float]]:
        pts = [p for p in (ctx.pose_point(i) for i in EMITTERS) if p]
        return pts or ctx.hand_centers()  # pose missing: fall back to tracked hands

    def update(self, ctx: EffectContext) -> None:
        cfg, t = self.config, ctx.now - self.started_at
        if t > cfg.gear_duration_s - 0.6 or ctx.dt <= 0.0:
            return
        emitters = self._emitters(ctx)
        if not emitters:
            return
        self._acc += ctx.dt * 5.0 * len(emitters) * cfg.particle_scale * cfg.intensity
        count = min(int(self._acc), 6)  # cap per frame so a long frame can't spawn a burst
        self._acc -= int(self._acc)
        size = 0.11 * ctx.min_dim
        for _ in range(count):
            x, y = emitters[int(self._rng.integers(len(emitters)))]
            self._smoke.emit(Puff(
                x + float(self._rng.uniform(-0.3, 0.3)) * size, y, size * 0.6, size * 1.8,
                ctx.now, float(self._rng.uniform(0.9, 1.5)),
                float(self._rng.uniform(-0.3, 0.3)) * size, -0.22 * ctx.height, 0.75))

    def render(self, frame: np.ndarray, ctx: EffectContext) -> None:
        cfg, now = self.config, ctx.now
        t = now - self.started_at
        env = envelope(t, 0.35, cfg.gear_duration_s, 0.6) * self.retire_factor(now)
        if env <= 0.0:
            return
        self._render_aura(frame, ctx, env)
        self._render_trails(frame, ctx, env)
        self._smoke.render(frame, now, opacity=cfg.intensity * env, tint=(0.95, 0.9, 1.0))

    def _render_aura(self, frame, ctx, env) -> None:
        cfg = self.config
        unit = ctx.min_dim
        box = ctx.person_bbox()
        if box is None:
            return
        pad = 0.15 * unit
        roi = (max(int(box[0] - pad), 0), max(int(box[1] - pad), 0),
               min(int(box[2] + pad), ctx.width), min(int(box[3] + pad), ctx.height))
        if roi[2] - roi[0] < 4 or roi[3] - roi[1] < 4:
            return
        canvas = GlowCanvas(roi, min(cfg.glow_scale, 0.35))
        thickness = 0.075 * unit
        drawn = False
        for a, b in BONES:
            pa, pb = ctx.pose_point(a), ctx.pose_point(b)
            if pa and pb:
                canvas.line(pa, pb, AURA, thickness)
                drawn = True
        nose = ctx.pose_point(NOSE)
        if nose:
            canvas.circle(nose, 0.09 * unit, AURA)
            drawn = True
        if not drawn:  # no pose: aura around tracked hands only
            for hx, hy in ctx.hand_centers():
                canvas.circle((hx, hy), 0.08 * unit, AURA)
        pulse = 0.75 + 0.25 * math.sin(2 * math.pi * 1.2 * (ctx.now - self.started_at))
        canvas.composite(frame, sigma=0.05 * unit, core_gain=0.3, glow_gain=1.0,
                         master=env * pulse * cfg.intensity * 0.6)

    def _render_trails(self, frame, ctx, env) -> None:
        cfg = self.config
        names = ctx.history.keys()
        keys = [k for k in names if k.startswith("wrist")] or [
            k for k in names if k.startswith("hand")]
        tracks = {k: ctx.history.track(k, ctx.now - 0.45) for k in keys}
        pts = [ctx.px(s[1], s[2]) for samples in tracks.values() for s in samples]
        if len(pts) < 2:
            return
        pad = 0.08 * ctx.min_dim
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        roi = (max(int(min(xs) - pad), 0), max(int(min(ys) - pad), 0),
               min(int(max(xs) + pad), ctx.width), min(int(max(ys) + pad), ctx.height))
        if roi[2] - roi[0] < 4 or roi[3] - roi[1] < 4:
            return
        canvas = GlowCanvas(roi, cfg.glow_scale)
        drawn = False
        for key in keys:
            samples = tracks[key]
            n = len(samples)
            for i in range(1, n):
                f = i / n  # older segments are fainter and thinner
                p0, p1 = ctx.px(samples[i - 1][1], samples[i - 1][2]), ctx.px(samples[i][1],
                                                                              samples[i][2])
                if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 0.5:
                    continue
                th = max(1.0, 0.035 * ctx.min_dim * f)
                canvas.line(p0, p1, tuple(int(c * f) for c in TRAIL), th)
                canvas.line(p0, p1, tuple(int(c * f * f) for c in TRAIL_CORE), th * 0.4)
                drawn = True
        if drawn:
            canvas.composite(frame, sigma=0.012 * ctx.min_dim, core_gain=1.0, glow_gain=0.9,
                             master=env * cfg.intensity)


def make_gear_second(event, config: VfxConfig, services, now: float):
    if event.kind != "activated":
        return None
    return GearSecondEffect(config, now, services.smoke_sheet, config.seed)
