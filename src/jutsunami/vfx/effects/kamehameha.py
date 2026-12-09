"""Kamehameha-inspired effect: hand-anchored energy charge, then a directed beam."""

from __future__ import annotations

import math
from collections import deque

import numpy as np

from ..compositing import GlowCanvas, ease_out
from ..config import VfxConfig
from ..context import L_ELBOW, L_WRIST, R_ELBOW, R_WRIST, EffectContext
from ..events import EffectEvent
from .base import Effect

OUTER, MID, INNER, CORE = (200, 90, 20), (255, 170, 60), (255, 230, 170), (255, 255, 255)


def ray_to_frame_edge(origin: tuple[float, float], d: tuple[float, float], width: int, height: int
                      ) -> float:
    """Distance from origin along unit vector d to the frame boundary (>= 1)."""
    ox, oy = origin
    candidates = []
    if d[0] > 1e-6:
        candidates.append((width - ox) / d[0])
    elif d[0] < -1e-6:
        candidates.append((0 - ox) / d[0])
    if d[1] > 1e-6:
        candidates.append((height - oy) / d[1])
    elif d[1] < -1e-6:
        candidates.append((0 - oy) / d[1])
    return max(min((c for c in candidates if c > 0), default=1.0), 1.0)


class KamehamehaEffect(Effect):
    move_id = "kamehameha"

    def __init__(self, config: VfxConfig, started_at: float, firing: bool = False, seed: int = 0):
        super().__init__(config, started_at)
        self.state = "fire" if firing else "charge"
        self.charge_started = started_at
        self.last_charge_event = started_at
        self.fire_started: float | None = started_at if firing else None
        self.anchor_norm: tuple[float, float] | None = None
        self.last_seen: float | None = None
        self.trail: deque[tuple[float, float, float]] = deque(maxlen=90)
        self.direction: tuple[float, float] | None = None
        self.direction_source: str | None = None
        self._seed = seed

    # -- events / lifecycle --------------------------------------------------------------------
    def on_event(self, event: EffectEvent, now: float) -> bool:
        if event.kind == "charging":
            if self.state == "charge":
                self.last_charge_event = now
            return True
        if event.kind == "activated" and self.state == "charge":
            self.state, self.fire_started, self.direction = "fire", now, None
            return True
        return False

    def finished(self, now: float) -> bool:
        if self.retired_done(now):
            return True
        if self.state == "fire":
            return now - (self.fire_started or now) >= self.config.kamehameha_beam_s
        return now - self.last_charge_event > self.config.kamehameha_charge_timeout_s

    # -- anchoring -----------------------------------------------------------------------------
    def _anchor(self, ctx: EffectContext):
        hands = ctx.hand_centers()
        w, h = ctx.width, ctx.height
        if hands:
            pts = np.array(hands[:2], float)
            mid = pts.mean(axis=0)
            self.anchor_norm = (float(mid[0]) / w, float(mid[1]) / h)
            self.last_seen = ctx.now
            if self.state == "charge":
                self.trail.append((ctx.now, *self.anchor_norm))
            return (float(mid[0]), float(mid[1])), 1.0
        if self.anchor_norm is not None and self.last_seen is not None:
            lost = ctx.now - self.last_seen
            return (self.anchor_norm[0] * w, self.anchor_norm[1] * h), max(0.0, 1.0 - lost / 0.35)
        return None, 0.0

    def _choose_direction(self, ctx: EffectContext, anchor: tuple[float, float]):
        w, h = ctx.width, ctx.height
        if len(self.trail) >= 2:  # 1) continue the charge -> release hand motion
            t0, x0, y0 = self.trail[0]
            v = np.array([anchor[0] - x0 * w, anchor[1] - y0 * h])
            if np.linalg.norm(v) >= 0.06 * w:
                return tuple(v / np.linalg.norm(v)), "hand_motion"
        arms = []  # 2) forearm direction from pose
        for elbow, wrist in ((L_ELBOW, L_WRIST), (R_ELBOW, R_WRIST)):
            e, wr = ctx.pose_point(elbow), ctx.pose_point(wrist)
            if e and wr:
                arms.append((wr[0] - e[0], wr[1] - e[1]))
        if arms:
            v = np.mean(np.array(arms, float), axis=0)
            if np.linalg.norm(v) >= 0.04 * w:
                return tuple(v / np.linalg.norm(v)), "forearm"
        return ((1.0, 0.0) if anchor[0] < w / 2 else (-1.0, 0.0)), "horizontal_default"

    # -- rendering -----------------------------------------------------------------------------
    def render(self, frame: np.ndarray, ctx: EffectContext) -> None:
        anchor, vis = self._anchor(ctx)
        if anchor is None:  # never saw hands: nothing to anchor to, draw nothing
            return
        if self.state != "charge" and self.direction is None:
            self.direction, self.direction_source = self._choose_direction(ctx, anchor)
        draw = self._render_charge if self.state == "charge" else self._render_fire
        for view in ctx.clone_views:  # each Shadow Clone performs the same move
            hands = [p for _, p in view.hands()]
            origin = tuple(np.mean(hands[:2], axis=0)) if hands else view.map(anchor)
            draw(frame, ctx, origin, vis, view.scale, view.opacity)
        draw(frame, ctx, anchor, vis)

    def _render_charge(self, frame, ctx, anchor, vis, scale=1.0, opacity=1.0) -> None:
        cfg, now = self.config, ctx.now
        t = now - self.charge_started
        c = min(max(t / 1.0, 0.0), 1.0)
        r = (0.035 + 0.05 * c) * ctx.min_dim * scale * (1.0 + 0.06 * math.sin(2 * math.pi * 9 * t))
        half = 4.2 * r
        roi = (anchor[0] - half, anchor[1] - half, anchor[0] + half, anchor[1] + half)
        roi = (max(int(roi[0]), 0), max(int(roi[1]), 0), min(int(roi[2]), ctx.width),
               min(int(roi[3]), ctx.height))
        if roi[2] - roi[0] < 4 or roi[3] - roi[1] < 4:
            return
        canvas = GlowCanvas(roi, cfg.glow_scale)
        canvas.circle(anchor, r * 1.9, OUTER)
        canvas.circle(anchor, r * 1.35, MID)
        canvas.circle(anchor, r * 0.85, INNER)
        canvas.circle(anchor, r * 0.5, CORE)
        n = max(4, int(18 * cfg.particle_scale))
        for i in range(n):  # particles converge on the charge point
            phase = (t * 1.3 + i / n) % 1.0
            rad = (1.0 - phase) * r * 3.0
            ang = i * 2.399963 + t * 2.0
            p = (anchor[0] + math.cos(ang) * rad, anchor[1] + math.sin(ang) * rad)
            q = (anchor[0] + math.cos(ang) * rad * 0.8, anchor[1] + math.sin(ang) * rad * 0.8)
            canvas.line(p, q, INNER, max(1.0, 0.012 * ctx.min_dim))
        rng = np.random.default_rng(int(t * 18) * 7 + self._seed)
        for _ in range(3 if cfg.quality == "full" else 1):  # lightning arcs, flicker per 1/18 s
            ang = float(rng.uniform(0, math.tau))
            pts = []
            for k in range(1, 6):
                rr = 0.5 * r + k * 0.38 * r
                jitter = float(rng.uniform(-0.25, 0.25)) * r
                pts.append((anchor[0] + math.cos(ang) * rr - math.sin(ang) * jitter,
                            anchor[1] + math.sin(ang) * rr + math.cos(ang) * jitter))
            canvas.polyline([anchor] + pts, CORE, max(1.0, 0.006 * ctx.min_dim))
        gap = now - self.last_charge_event
        fizzle = max(0.0, 1.0 - gap / max(cfg.kamehameha_charge_timeout_s, 1e-3))
        master = vis * fizzle * cfg.intensity * min(1.0, t / 0.15 + 0.2) * self.retire_factor(now)
        master *= opacity
        canvas.composite(frame, sigma=0.6 * r, core_gain=1.0, glow_gain=1.2, master=master)

    def _render_fire(self, frame, ctx, anchor, vis, scale=1.0, opacity=1.0) -> None:
        cfg, now = self.config, ctx.now
        t = now - (self.fire_started or now)
        dur = cfg.kamehameha_beam_s
        if self.direction is None:
            self.direction, self.direction_source = self._choose_direction(ctx, anchor)
        d = self.direction
        unit = ctx.min_dim * scale
        width = 0.055 * unit * ease_out(t / 0.12) * (1.0 + 0.07 * math.sin(2 * math.pi * 11 * t))
        tail = max(0.0, (t - (dur - 0.45)) / 0.45)
        env = (1.0 - tail) * self.retire_factor(now)
        if width < 1.0 or env <= 0.0:
            return
        ext = ease_out(t / 0.25)
        origin = anchor
        length = ray_to_frame_edge(origin, d, ctx.width, ctx.height) * ext
        end = (origin[0] + d[0] * length, origin[1] + d[1] * length)
        pad = 5.0 * width
        roi = (max(int(min(origin[0], end[0]) - pad), 0), max(int(min(origin[1], end[1]) - pad), 0),
               min(int(max(origin[0], end[0]) + pad), ctx.width),
               min(int(max(origin[1], end[1]) + pad), ctx.height))
        if roi[2] - roi[0] < 4 or roi[3] - roi[1] < 4:
            return
        canvas = GlowCanvas(roi, cfg.glow_scale)
        for mult, color in ((2.4, OUTER), (1.5, MID), (0.8, INNER), (0.3, CORE)):
            canvas.line(origin, end, color, width * mult)
        perp = (-d[1], d[0])
        rng = np.random.default_rng(self._seed + 11)
        for _ in range(max(2, int(8 * cfg.particle_scale))):  # energy streaks scrolling along beam
            k = float(rng.uniform(-0.8, 0.8)) * width
            s0 = ((t * 3.0 + float(rng.uniform(0, 1))) % 1.0) * length
            a = (origin[0] + d[0] * s0 + perp[0] * k, origin[1] + d[1] * s0 + perp[1] * k)
            b = (a[0] + d[0] * 0.18 * length, a[1] + d[1] * 0.18 * length)
            canvas.line(a, b, INNER, max(1.0, 0.08 * width))
        canvas.circle(origin, 1.15 * width, MID)
        canvas.circle(origin, 0.6 * width, CORE)
        for i in range(2):  # shock rings at the source
            u = (t * 1.4 + i * 0.5) % 1.0
            canvas.circle(origin, width * (0.8 + 2.6 * u), MID, max(1.0, 0.1 * width))
        if ext > 0.95:  # impact flash at the far end
            canvas.circle(end, 1.4 * width, MID)
            canvas.circle(end, 0.7 * width, CORE)
        canvas.composite(frame, sigma=0.55 * width, core_gain=1.0, glow_gain=1.1,
                         master=env * cfg.intensity * max(vis, 0.6) * opacity)


def make_kamehameha(event, config: VfxConfig, services, now: float):
    return KamehamehaEffect(config, now, firing=event.kind == "activated", seed=config.seed)
