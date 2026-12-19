"""Hand-held jutsu effects: a Rasengan-inspired sphere and Chidori-inspired lightning.

Both are original procedural drawings (no footage or art). After the gate activates one, the
effect follows the hand that made the pose, charges up while the pose is held, and fades once
the pose is dropped. A Rasengan that is fully charged can be thrown with a fast flick of the
hand. Every effect is repeated on each Shadow Clone (``ctx.clone_views``) at the clone's own
hand, so a clone appears to perform the same jutsu.
"""

from __future__ import annotations

import math
from collections import deque

import cv2
import numpy as np

from ...domain import Hand
from ...features import hand_center, hand_scale, open_hand_score, palm_direction
from ..compositing import GlowCanvas, ease_out
from ..config import VfxConfig
from ..context import CloneView, EffectContext
from .base import Effect


class HandJutsuEffect(Effect):
    """Shared tracking, charge level, clone replication and activation shockwave."""

    anchor_lead = 0.4  # anchor = hand centre + lead * hand size along the fingers
    ring_color = (255, 200, 120)
    flash_color = (60, 40, 20)
    throwable = False

    def __init__(self, config: VfxConfig, started_at: float, seed: int = 0) -> None:
        super().__init__(config, started_at)
        self._seed = seed
        self.handedness: str | None = None
        self.anchor: tuple[float, float] | None = None
        self.radius = 0.0
        self.power = 0.0
        self.first_ok: float | None = None
        self.last_ok = started_at
        self.state = "held"  # held -> thrown
        self.thrown_at: float | None = None
        self.throw_origin: tuple[float, float] = (0.0, 0.0)
        self.throw_dir: tuple[float, float] = (1.0, 0.0)
        self._lead: tuple[float, float] = (0.0, 0.0)  # anchor minus hand centre, pixels
        self._track: deque[tuple[float, float, float]] = deque(maxlen=12)

    # -- pose ------------------------------------------------------------------------------------
    def pose_score(self, hand: Hand) -> float:
        raise NotImplementedError

    def pose_ok(self, hand: Hand) -> bool:
        return open_hand_score(hand) >= 0.4 and self.pose_score(hand) >= 0.5

    def _pick_hand(self, ctx: EffectContext) -> Hand | None:
        obs = ctx.observation
        if obs is None or not obs.hands:
            return None
        if self.handedness is None:
            hand = max(obs.hands, key=lambda h: self.pose_score(h) + open_hand_score(h))
            self.handedness = hand.handedness
            return hand
        same = [h for h in obs.hands if h.handedness == self.handedness]
        if len(same) == 1:
            return same[0]
        if not same:
            return None
        pool = same
        if self.anchor is None:
            return max(pool, key=self.pose_score)
        ax, ay = self.anchor
        return min(pool, key=lambda h: math.dist(ctx.px(*hand_center(h)), (ax, ay)))

    # -- lifecycle -------------------------------------------------------------------------------
    def update(self, ctx: EffectContext) -> None:
        cfg, now = self.config, ctx.now
        if self.state == "thrown":
            return
        hand = self._pick_hand(ctx)
        if hand is not None:
            cx, cy = ctx.px(*hand_center(hand))
            d = palm_direction(hand)
            size = hand_scale(hand) * ctx.height
            self._lead = (float(d[0]) * self.anchor_lead * size,
                          float(d[1]) * self.anchor_lead * size)
            self.anchor = (cx + self._lead[0], cy + self._lead[1])
            self.radius = float(np.clip(0.75 * size, 0.045 * ctx.min_dim, 0.2 * ctx.min_dim))
            self._track.append((now, *self.anchor))
        else:
            self._track.clear()
        if hand is not None and self.pose_ok(hand):
            self.last_ok = now
            self.first_ok = self.first_ok if self.first_ok is not None else now
            self.power = min(1.0, self.power + ctx.dt / 0.4)
        elif now - self.last_ok > cfg.hand_jutsu_grace_s:
            self.power = max(0.0, self.power - ctx.dt / 0.3)
        if self.first_ok is None and self.age(now) < 0.05:
            self.first_ok = now  # activation itself proves the pose; start charging at once
            self.power = max(self.power, 0.15)
        if self.throwable and hand is not None and self.power >= 0.85:
            self._maybe_throw(ctx)

    def _maybe_throw(self, ctx: EffectContext) -> None:
        now = ctx.now
        recent = [s for s in self._track if now - s[0] <= 0.12]
        # At 5-8 FPS one sample interval exceeds the normal smoothing window.
        if len(recent) == 1 and len(self._track) >= 2 and now - self._track[-2][0] <= 0.20:
            recent.insert(0, self._track[-2])
        if len(recent) < 2 or recent[-1][0] - recent[0][0] < 0.03:
            return
        (t0, x0, y0), (t1, x1, y1) = recent[0], recent[-1]
        vx, vy = (x1 - x0) / (t1 - t0), (y1 - y0) / (t1 - t0)
        speed = math.hypot(vx, vy)
        if speed / ctx.height < self.config.rasengan_throw_speed:
            return
        self.state, self.thrown_at = "thrown", now
        self.throw_origin = (x1, y1)
        self.throw_dir = (vx / speed, vy / speed)

    def flight_position(self, now: float, height: int) -> tuple[float, float]:
        t = now - (self.thrown_at or now)
        travel = self.config.rasengan_flight_speed * height * t
        return (self.throw_origin[0] + self.throw_dir[0] * travel,
                self.throw_origin[1] + self.throw_dir[1] * travel)

    def finished(self, now: float) -> bool:
        if self.retired_done(now) or self.age(now) >= self.config.hand_jutsu_max_s:
            return True
        if self.state == "thrown":
            return now - (self.thrown_at or now) >= 2.0
        return self.power <= 0.0 and self.age(now) > 0.3

    # -- drawing ---------------------------------------------------------------------------------
    def draw_at(self, frame: np.ndarray, ctx: EffectContext, pos: tuple[float, float],
                radius: float, strength: float, copy_index: int) -> None:
        raise NotImplementedError

    def _clone_anchor(self, view: CloneView, user_anchor: tuple[float, float]):
        """The matching hand of the clone (from the clone's own landmarks) or a mapped point."""
        hands = view.hands()
        same = [p for side, p in hands if side == self.handedness]
        if len(same) == 1:
            c = same[0]
            return (c[0] + self._lead[0] * view.scale, c[1] + self._lead[1] * view.scale)
        if hands:
            target = view.map(user_anchor)
            c = min((p for _, p in hands), key=lambda p: math.dist(p, target))
            return (c[0] + self._lead[0] * view.scale, c[1] + self._lead[1] * view.scale)
        return view.map(user_anchor)

    def render(self, frame: np.ndarray, ctx: EffectContext) -> None:
        if self.anchor is None:
            return
        now = ctx.now
        level = ease_out(self.power) * self.retire_factor(now) * self.config.intensity
        if self.state == "thrown":
            level = self.retire_factor(now) * self.config.intensity
            pos = self.flight_position(now, ctx.height)
            for i, view in enumerate(ctx.clone_views, start=1):
                self.draw_at(frame, ctx, view.map(pos), self.radius * view.scale,
                             level * view.opacity, i)
            self.draw_at(frame, ctx, pos, self.radius, level, 0)
            return
        if level <= 0.01:
            return
        for i, view in enumerate(ctx.clone_views, start=1):
            self.draw_at(frame, ctx, self._clone_anchor(view, self.anchor),
                         self.radius * view.scale, level * view.opacity, i)
        self.draw_at(frame, ctx, self.anchor, self.radius, level, 0)
        self._shockwave(frame, ctx)

    def _shockwave(self, frame: np.ndarray, ctx: EffectContext) -> None:
        """Expanding ring and a brief tint flash when the jutsu first forms."""
        if self.first_ok is None or self.anchor is None:
            return
        t = ctx.now - self.first_ok
        if t > 0.5:
            return
        if t < 0.12:
            k = (1.0 - t / 0.12) * self.config.intensity
            cv2.add(frame, tuple(float(c) * k for c in self.flash_color) + (0.0,), dst=frame)
        r = self.radius * (1.2 + 4.0 * ease_out(t / 0.5))
        half = r + 0.1 * self.radius
        ax, ay = self.anchor
        roi = (max(int(ax - half), 0), max(int(ay - half), 0),
               min(int(ax + half) + 1, ctx.width), min(int(ay + half) + 1, ctx.height))
        if roi[2] - roi[0] < 4 or roi[3] - roi[1] < 4:
            return
        canvas = GlowCanvas(roi, self.config.glow_scale)
        canvas.circle(self.anchor, r, self.ring_color, max(1.0, 0.18 * self.radius * (1 - t / 0.5)))
        canvas.composite(frame, sigma=0.15 * self.radius, master=(1.0 - t / 0.5)
                         * self.config.intensity)


# -- Rasengan-inspired sphere -------------------------------------------------------------------
R_OUTER, R_DEEP = (170, 70, 10), (200, 100, 20)
R_MID, R_SWIRL, R_CORE = (255, 170, 70), (255, 225, 170), (255, 250, 235)


class RasenganEffect(HandJutsuEffect):
    move_id = "rasengan"
    anchor_lead = 0.55
    ring_color = (255, 190, 110)
    flash_color = (70, 45, 15)
    throwable = True

    def pose_score(self, hand: Hand) -> float:
        return float(np.clip((-palm_direction(hand)[1] + 0.1) / 0.6, 0.0, 1.0))

    def draw_at(self, frame, ctx, pos, radius, strength, copy_index) -> None:
        if strength <= 0.01 or radius < 2:
            return
        t = ctx.now - self.started_at
        r = radius * (0.45 + 0.55 * min(1.0, self.power + 0.25)) \
            * (1.0 + 0.04 * math.sin(2 * math.pi * 7 * t))
        trail = self.state == "thrown"
        reach = r * (3.0 if trail else 1.8)
        roi = (max(int(pos[0] - reach), 0), max(int(pos[1] - reach), 0),
               min(int(pos[0] + reach) + 1, ctx.width), min(int(pos[1] + reach) + 1, ctx.height))
        if roi[2] - roi[0] < 4 or roi[3] - roi[1] < 4:
            return
        canvas = GlowCanvas(roi, self.config.glow_scale)
        if trail:  # fading copies behind the flying sphere
            for k in range(1, 5):
                back = (pos[0] - self.throw_dir[0] * r * 0.55 * k,
                        pos[1] - self.throw_dir[1] * r * 0.55 * k)
                fade = 1.0 - k / 5
                canvas.circle(back, r * (1 - 0.12 * k), tuple(int(c * fade * 0.6) for c in R_MID))
        canvas.circle(pos, r * 1.05, R_OUTER)
        canvas.circle(pos, r * 0.82, R_DEEP)
        spin = t * 13.0 + copy_index * 0.7
        arms = 6 if self.config.quality == "full" else 4
        for k in range(arms):  # spiral arms wound inward
            base = spin + k * math.tau / arms
            pts = [(pos[0] + math.cos(base + u * 2.2) * r * (0.95 - 0.75 * u),
                    pos[1] + math.sin(base + u * 2.2) * r * 0.82 * (0.95 - 0.75 * u))
                   for u in np.linspace(0.0, 1.0, 9)]
            canvas.polyline(pts, R_SWIRL, max(1.0, 0.07 * r))
        for k in range(3):  # wind ring spinning the other way around the sphere
            a0 = -spin * 1.3 + k * math.tau / 3
            pts = [(pos[0] + math.cos(a0 + u) * r * 1.22, pos[1] + math.sin(a0 + u) * r * 1.05)
                   for u in np.linspace(0.0, 1.4, 7)]
            canvas.polyline(pts, R_MID, max(1.0, 0.05 * r))
        canvas.circle(pos, r * 0.28, R_CORE)
        canvas.composite(frame, sigma=0.3 * r, core_gain=0.95, glow_gain=0.8, master=strength)


# -- Chidori-inspired lightning -----------------------------------------------------------------
C_OUTER, C_MID, C_CORE = (255, 150, 40), (255, 215, 140), (255, 255, 255)


class ChidoriEffect(HandJutsuEffect):
    move_id = "chidori"
    anchor_lead = 0.35
    ring_color = (255, 230, 170)
    flash_color = (80, 60, 30)

    def pose_score(self, hand: Hand) -> float:
        return float(np.clip((palm_direction(hand)[1] + 0.1) / 0.6, 0.0, 1.0))

    def draw_at(self, frame, ctx, pos, radius, strength, copy_index) -> None:
        if strength <= 0.01 or radius < 2:
            return
        t = ctx.now - self.started_at
        tick = int(t * 24)  # lightning re-forms 24 times a second
        rng = np.random.default_rng(self._seed * 1000 + tick * 31 + copy_index * 7)
        r = radius * (0.5 + 0.5 * min(1.0, self.power + 0.25))
        reach = r * 3.6
        roi = (max(int(pos[0] - reach), 0), max(int(pos[1] - reach), 0),
               min(int(pos[0] + reach) + 1, ctx.width), min(int(pos[1] + reach) + 1, ctx.height))
        if roi[2] - roi[0] < 4 or roi[3] - roi[1] < 4:
            return
        canvas = GlowCanvas(roi, self.config.glow_scale)
        canvas.circle(pos, r * 0.75, C_OUTER)
        canvas.circle(pos, r * 0.45, C_MID)
        canvas.circle(pos, r * 0.22, C_CORE)
        bolts = 8 if self.config.quality == "full" else 4
        for b in range(bolts):
            ang = float(rng.uniform(0, math.tau))
            length = r * float(rng.uniform(1.3, 2.7))
            if b == 0 and tick % 3 == 0:  # an occasional long arc
                length = r * 3.4
            steps = 6
            pts = [pos]
            for k in range(1, steps + 1):
                along = length * k / steps
                jitter = float(rng.uniform(-0.35, 0.35)) * r * (0.4 + k / steps)
                pts.append((pos[0] + math.cos(ang) * along - math.sin(ang) * jitter,
                            pos[1] + math.sin(ang) * along + math.cos(ang) * jitter))
            canvas.polyline(pts, C_OUTER, max(1.0, 0.16 * r))
            canvas.polyline(pts, C_CORE, max(1.0, 0.05 * r))
            if rng.uniform() < 0.5:  # forked branch
                mid = pts[steps // 2]
                fork = ang + float(rng.choice((-0.8, 0.8)))
                end = (mid[0] + math.cos(fork) * length * 0.4,
                       mid[1] + math.sin(fork) * length * 0.4)
                canvas.polyline([mid, end], C_MID, max(1.0, 0.04 * r))
        flicker = 0.75 + 0.25 * float(rng.uniform())
        canvas.composite(frame, sigma=0.22 * r, core_gain=1.0, glow_gain=1.3,
                         master=strength * flicker)


def make_rasengan(event, config: VfxConfig, services, now: float):
    if event.kind != "activated":
        return None
    return RasenganEffect(config, now, config.seed)


def make_chidori(event, config: VfxConfig, services, now: float):
    if event.kind != "activated":
        return None
    return ChidoriEffect(config, now, config.seed)
