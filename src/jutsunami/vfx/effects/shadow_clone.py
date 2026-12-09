"""Shadow Clone: duplicates the user's real camera pixels.

The activation frame is segmented once (snapshot cutout, used for layout and as a fallback).
With live clones on, each clone is then re-cut from recent camera frames so it copies the
user's movement, and the effect publishes a ``CloneView`` per clone so hand effects (Rasengan,
Chidori, Kamehameha) can be repeated on every clone.
"""

from __future__ import annotations

from concurrent.futures import Future

import cv2
import numpy as np

from ..compositing import (
    PreparedSprite,
    blend_alpha,
    blend_prepared,
    ease_out,
    ease_out_back,
    envelope,
    protect_alpha,
)
from ..config import VfxConfig
from ..context import CloneView, EffectContext
from ..events import EffectEvent
from ..placement import PlacementPlan, plan_clone_placements
from ..segmentation import Cutout, CutoutFailure, LiveFeed, LiveFrame
from ..sprites import SpriteSheet
from .base import Effect
from .smoke import SmokeField


class ShadowCloneEffect(Effect):
    move_id = "shadow_clone"

    def __init__(self, config: VfxConfig, started_at: float, captured_frame: np.ndarray | None,
                 future: Future | None, sheet: SpriteSheet, seed: int = 0,
                 live: LiveFeed | None = None, captured_observation=None) -> None:
        super().__init__(config, started_at)
        self.live = live
        self.views: list[CloneView] = []
        self.live_frames_used = 0
        self._captured_obs = captured_observation
        self._live_cache: dict[tuple, tuple[np.ndarray, np.ndarray, int, int]] = {}
        self.state = "pending"  # pending -> ready | failed
        self.cutout: Cutout | None = None
        self.failure: str | None = None
        self.ready_at: float | None = None
        self.failed_at: float | None = None
        self._future = future
        self._captured = captured_frame
        self._rng = np.random.default_rng(seed)
        self._smoke = SmokeField(sheet)
        self._plan: PlacementPlan | None = None
        self._plan_key: tuple | None = None
        self._scaled: dict[tuple[int, int], PreparedSprite] = {}
        self._bursts: set[str] = set()
        if future is None or captured_frame is None:
            self._fail("no captured frame available", started_at)

    # -- state ---------------------------------------------------------------------------------
    def _fail(self, reason: str, now: float) -> None:
        self.state, self.failure, self.failed_at = "failed", reason, now
        self.label = f"SHADOW CLONE FALLBACK - no clones: {reason}"

    def _poll(self, now: float) -> None:
        if self.state != "pending":
            return
        assert self._future is not None
        if self._future.done():
            try:
                result = self._future.result()
            except Exception as exc:  # noqa: BLE001
                self._fail(f"segmentation error: {exc}", now)
                return
            if isinstance(result, CutoutFailure):
                self._fail(result.reason, now)
            else:
                self.cutout, self.state, self.ready_at = result, "ready", now
                self._captured = None  # release the full frame; only the cutout is needed
        elif now - self.started_at > self.config.segmentation_timeout_s:
            self._fail("segmentation timed out", now)

    def _total(self) -> float:
        c = self.config
        return c.clone_fade_in_s + c.clone_hold_s + c.clone_fade_out_s

    def finished(self, now: float) -> bool:
        if self.retired_done(now):
            return True
        if self.state == "failed":
            banner_s = self.config.fallback_banner_s
            return self.failed_at is not None and now - self.failed_at > banner_s
        if self.state == "ready":
            # let the dissolve smoke finish so nothing pops out when the clones end
            return (self.ready_at is not None and now - self.ready_at >= self._total()
                    and not self._smoke.puffs)
        return False

    def on_event(self, event: EffectEvent, now: float) -> bool:
        return False  # a new activation replaces this effect (re-capture)

    # -- planning ------------------------------------------------------------------------------
    def _plan_for(self, ctx: EffectContext) -> PlacementPlan:
        cut = self.cutout
        assert cut is not None
        key = (ctx.width, ctx.height)
        if self._plan is not None and self._plan_key == key:
            return self._plan
        factor = ctx.width / cut.frame_size[0]  # variable camera resolution: rescale to live frame
        bx0, by0, bx1, by1 = (v * factor for v in cut.bbox)
        cw, ch = int(round((cut.bbox[2] - cut.bbox[0]) * factor)), int(round(
            (cut.bbox[3] - cut.bbox[1]) * factor))
        live = ctx.person_bbox()
        person = live if live is not None else (bx0, by0, bx1, by1)
        # ctx.height may differ in aspect; bottom clipping is decided on the source geometry
        self._plan = plan_clone_placements((cw, ch), person, key, self.config, cut.touches_bottom)
        self._plan_key = key
        self._scaled.clear()
        return self._plan

    def _sprite(self, placement, pop: float) -> PreparedSprite:
        """Scaled, prepared cutout; the pop scale is quantised so each size is built only once."""
        cut = self.cutout
        assert cut is not None
        q = round(pop * 24) / 24.0
        key = (max(1, int(round(placement.width * q))), max(1, int(round(placement.height * q))))
        sprite = self._scaled.get(key)
        if sprite is None:
            interp = cv2.INTER_AREA if key[0] < cut.bgr.shape[1] else cv2.INTER_LINEAR
            sprite = PreparedSprite(
                cv2.resize(cut.bgr, key, interpolation=interp),
                np.clip(cv2.resize(cut.alpha, key, interpolation=cv2.INTER_LINEAR), 0.0, 1.0),
            )
            self._scaled[key] = sprite
        return sprite

    # -- rendering -----------------------------------------------------------------------------
    def render(self, frame: np.ndarray, ctx: EffectContext) -> None:
        now = ctx.now
        self._poll(now)
        self.views = []
        if self.live is not None and self.state != "failed":
            self.live.want(now)  # keep live segmentation running only while clones are needed
        if self.state == "ready":
            self._render_clones(frame, ctx)
        elif self.state == "failed":
            self._render_fallback(frame, ctx)

    def _render_clones(self, frame: np.ndarray, ctx: EffectContext) -> None:
        c = self.config
        assert self.ready_at is not None
        t = ctx.now - self.ready_at
        plan = self._plan_for(ctx)
        total = self._total()
        fade = envelope(t, c.clone_fade_in_s, total, c.clone_fade_out_s)
        fade *= self.retire_factor(ctx.now)
        in_phase = ease_out(t / c.clone_fade_in_s) if t < c.clone_fade_in_s else 1.0
        pop = 0.65 + 0.35 * ease_out_back(t / c.clone_fade_in_s) if t < c.clone_fade_in_s else 1.0
        opacity = fade * c.clone_opacity * c.intensity
        live_box = ctx.person_bbox()
        protect = None
        if live_box is not None:
            m = 0.04 * ctx.min_dim
            protect = (live_box[0] - m, live_box[1] - m, live_box[2] + m, live_box[3] + m)
        for index, placement in enumerate(plan.placements):
            sprite = self._sprite(placement, pop)
            h, w = sprite.h, sprite.w
            cx = placement.x + placement.width / 2
            bottom = placement.y + placement.height + (1.0 - in_phase) * 0.04 * placement.height
            x, y = int(round(cx - w / 2)), int(round(bottom - h))
            draw_opacity = opacity * min(1.0, in_phase * 1.4)
            cut = self.cutout
            assert cut is not None
            factor = ctx.width / cut.frame_size[0]
            bbox = tuple(v * factor for v in cut.bbox)
            scale = w / max(bbox[2] - bbox[0], 1.0)
            offset = (x - bbox[0] * scale, y - bbox[1] * scale)
            live = self._live_patch(ctx, bbox, scale, offset)
            if live is not None:
                bgr, alpha, lx, ly = live
                alpha = self._behind_user(alpha, lx, ly)
                blend_alpha(frame, bgr, alpha, lx, ly, draw_opacity)
                observation = self.live.latest.observation if self.live and self.live.latest \
                    else None
            else:
                if protect is not None and not (protect[2] <= x or protect[0] >= x + w
                                                or protect[3] <= y or protect[1] >= y + h):
                    # rare: clone overlaps the live user, so carve a feathered hole (slower)
                    alpha = protect_alpha(sprite.alpha, (x, y), protect, 0.03 * ctx.min_dim)
                    blend_alpha(frame, sprite.bgr, alpha, x, y, draw_opacity)
                else:
                    blend_prepared(frame, sprite, x, y, draw_opacity)
                observation = self._captured_obs
            self.views.append(CloneView(scale, offset, draw_opacity, observation, ctx.width,
                                        ctx.height))
            box = (x, y + 0.15 * h, x + w, y + h)
            if f"in{index}" not in self._bursts:
                self._bursts.add(f"in{index}")
                n = max(3, int(16 * self.config.particle_scale))
                self._smoke.burst(self._rng, self.ready_at, box, n, 0.95 * w, 1.1, 0.95, 0.2 * h)
            fade_out_start = total - c.clone_fade_out_s
            if t >= fade_out_start and f"out{index}" not in self._bursts:
                self._bursts.add(f"out{index}")
                n = max(3, int(12 * self.config.particle_scale))
                self._smoke.burst(self._rng, ctx.now, box, n, 0.85 * w, 0.9, 0.85, 0.12 * h)
        self._smoke.render(frame, ctx.now, opacity=c.intensity)
        if plan.notes and t < 2.0:
            self._banner(frame, "SHADOW CLONE: " + plan.notes[0])

    def _behind_user(self, alpha: np.ndarray, x: int, y: int) -> np.ndarray:
        """Hide the clone wherever the user's own silhouette (live mask) is: user in front."""
        latest = self.live.latest if self.live is not None else None
        if latest is None:
            return alpha
        h, w = alpha.shape[:2]
        fh, fw = latest.mask.shape[:2]
        x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, fw), min(y + h, fh)
        if x1 <= x0 or y1 <= y0:
            return alpha
        user = np.clip((latest.mask[y0:y1, x0:x1] - 0.35) / 0.3, 0.0, 1.0)
        if not user.any():
            return alpha
        out = alpha.copy()
        out[y0 - y : y1 - y, x0 - x : x1 - x] *= 1.0 - user
        return out

    def _live_frame(self, ctx: EffectContext) -> LiveFrame | None:
        if self.live is None:
            return None
        latest = self.live.latest
        if latest is None or latest.t < self.started_at - 0.05:
            return None  # only frames from this activation on
        if ctx.now - latest.t > self.config.clone_live_max_age_s:
            return None
        if latest.frame.shape[:2] != (ctx.height, ctx.width):
            return None
        return latest

    def _live_patch(self, ctx: EffectContext, bbox, scale: float, offset):
        """Scaled crop + alpha of the newest live frame around where the user was captured.

        The source window is wider than the captured person so arm movements stay in the clone.
        Returns (bgr, alpha, x, y) in frame coordinates, or None to use the snapshot cutout.
        """
        latest = self._live_frame(ctx)
        if latest is None:
            return None
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x0 = int(max(bbox[0] - 0.35 * bw, 0))
        x1 = int(min(bbox[2] + 0.35 * bw, ctx.width))
        y0 = int(max(bbox[1] - 0.15 * bh, 0))
        y1 = ctx.height
        if x1 - x0 < 8 or y1 - y0 < 8:
            return None
        dx, dy = int(round(x0 * scale + offset[0])), int(round(y0 * scale + offset[1]))
        size = (max(1, int(round((x1 - x0) * scale))), max(1, int(round((y1 - y0) * scale))))
        key = (latest.serial, x0, y0, x1, y1, size)
        cached = self._live_cache.get(key)
        if cached is None:
            if len(self._live_cache) > 4:
                self._live_cache.clear()
            interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
            bgr = cv2.resize(latest.frame[y0:y1, x0:x1], size, interpolation=interp)
            soft = np.clip((latest.mask[y0:y1, x0:x1] - 0.35) / 0.3, 0.0, 1.0)
            alpha = cv2.resize(soft.astype(np.float32), size, interpolation=cv2.INTER_LINEAR)
            rows, cols = np.nonzero(alpha.max(axis=1) > 0.01)[0], np.nonzero(
                alpha.max(axis=0) > 0.01)[0]
            if rows.size == 0:
                return None
            r0, r1, c0, c1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1  # drop empty margins
            cached = (bgr[r0:r1, c0:c1], alpha[r0:r1, c0:c1], int(c0), int(r0))
            self._live_cache[key] = cached
            self.live_frames_used += 1
        bgr, alpha, cx, cy = cached
        return bgr, alpha, dx + cx, dy + cy  # the position differs per clone; the crop does not

    def _render_fallback(self, frame: np.ndarray, ctx: EffectContext) -> None:
        box = ctx.person_bbox() or (0.3 * ctx.width, 0.2 * ctx.height, 0.7 * ctx.width, ctx.height)
        if "fb" not in self._bursts:
            self._bursts.add("fb")
            n = max(2, int(6 * self.config.particle_scale))
            for gx in (box[0] - 0.12 * ctx.width, box[2] + 0.12 * ctx.width):
                area = (gx - 20, box[3] * 0.5, gx + 20, box[3] * 0.9)
                self._smoke.burst(self._rng, ctx.now, area,
                                  n, 0.12 * ctx.min_dim, 1.2, 0.6, 0.05 * ctx.height)
        self._smoke.render(frame, ctx.now, opacity=0.6 * self.config.intensity)
        self._banner(frame, self.label or "SHADOW CLONE FALLBACK")

    @staticmethod
    def _banner(frame: np.ndarray, text: str) -> None:
        h, w = frame.shape[:2]
        scale = max(0.4, min(w, 1280) / 1280 * 0.8)
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, 2)
        x, y = 12, h - 40
        cv2.rectangle(frame, (x - 6, y - th - 8), (min(x + tw + 6, w - 1), y + 8), (20, 20, 60), -1)
        cv2.putText(frame, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, (80, 200, 255), 2,
                    cv2.LINE_AA)
