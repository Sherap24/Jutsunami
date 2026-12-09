"""Procedural smoke puffs (frame-time based) used for clone transitions and steam.

Rendering accumulates all puffs into one reduced-resolution premultiplied layer and composites it
once, which is much cheaper than blending every puff onto the full frame.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from ..compositing import ease_out
from ..sprites import SpriteSheet


@dataclass
class Puff:
    x: float
    y: float
    size0: float
    size1: float
    t0: float
    life: float
    dx: float = 0.0
    dy: float = 0.0
    peak: float = 0.8


class SmokeField:
    MAX_PUFFS = 96

    def __init__(self, sheet: SpriteSheet) -> None:
        self.sheet = sheet
        self.puffs: list[Puff] = []
        self._cache: dict[tuple[int, int], tuple[np.ndarray, np.ndarray]] = {}

    def emit(self, puff: Puff) -> None:
        if len(self.puffs) < self.MAX_PUFFS:
            self.puffs.append(puff)

    def burst(self, rng: np.random.Generator, now: float, box: tuple[float, float, float, float],
              count: int, size: float, life: float = 1.0, peak: float = 0.8,
              rise: float = 0.0) -> None:
        x0, y0, x1, y1 = box
        for _ in range(count):
            self.emit(Puff(
                x=float(rng.uniform(x0, x1)), y=float(rng.uniform(y0, y1)),
                size0=size * float(rng.uniform(0.5, 0.8)),
                size1=size * float(rng.uniform(1.1, 1.6)),
                t0=now + float(rng.uniform(0.0, 0.18)), life=life * float(rng.uniform(0.8, 1.2)),
                dx=float(rng.uniform(-0.15, 0.15)) * size, dy=-rise * float(rng.uniform(0.6, 1.2)),
                peak=peak,
            ))

    def _sprite(self, index: int, size: int) -> tuple[np.ndarray, np.ndarray]:
        key = (index, size)
        hit = self._cache.get(key)
        if hit is None:
            sprite = self.sheet.frames[index]
            hit = (
                cv2.resize(sprite.bgr, (size, size), interpolation=cv2.INTER_LINEAR).astype(
                    np.float32),
                cv2.resize(sprite.alpha, (size, size), interpolation=cv2.INTER_LINEAR),
            )
            if len(self._cache) > 400:
                self._cache.clear()
            self._cache[key] = hit
        return hit

    def render(self, frame: np.ndarray, now: float, opacity: float = 1.0,
               tint: tuple[float, float, float] = (1.0, 1.0, 1.0), scale: float = 0.6) -> int:
        n = len(self.sheet.frames)
        alive: list[Puff] = []
        draws = []  # (cx, cy, size, frame_index, fade)
        for p in self.puffs:
            u = (now - p.t0) / p.life
            if u >= 1.0:
                continue
            alive.append(p)
            if u < 0.0:
                continue
            size = max(4.0, p.size0 + (p.size1 - p.size0) * ease_out(u))
            fade = (1.0 - u) ** 0.7 * min(1.0, u * 8.0 + 0.2) * p.peak * opacity
            if fade > 0.005:
                draws.append((p.x + p.dx * u * 3, p.y + p.dy * u, size, min(int(u * n), n - 1),
                              fade))
        self.puffs = alive
        if not draws:
            return 0
        height, width = frame.shape[:2]
        x0 = max(int(min(d[0] - d[2] / 2 for d in draws)), 0)
        y0 = max(int(min(d[1] - d[2] / 2 for d in draws)), 0)
        x1 = min(int(max(d[0] + d[2] / 2 for d in draws)) + 1, width)
        y1 = min(int(max(d[1] + d[2] / 2 for d in draws)) + 1, height)
        if x1 - x0 < 2 or y1 - y0 < 2:
            return 0
        aw, ah = max(1, int((x1 - x0) * scale)), max(1, int((y1 - y0) * scale))
        acc_c = np.zeros((ah, aw, 3), np.float32)  # premultiplied colour
        acc_a = np.zeros((ah, aw), np.float32)
        drawn = 0
        for cx, cy, size, index, fade in draws:
            sb = max(4, int(size * scale) // 4 * 4)  # bucketed size keeps the sprite cache small
            bgr, alpha = self._sprite(index, sb)
            px = int((cx - x0) * scale - sb / 2)
            py = int((cy - y0) * scale - sb / 2)
            sx0, sy0 = max(-px, 0), max(-py, 0)
            ex, ey = min(sb, aw - px), min(sb, ah - py)
            if ex <= sx0 or ey <= sy0:
                continue
            a = (alpha[sy0:ey, sx0:ex] * fade)[:, :, None]
            dc = acc_c[py + sy0 : py + ey, px + sx0 : px + ex]
            da = acc_a[py + sy0 : py + ey, px + sx0 : px + ex]
            dc[:] = bgr[sy0:ey, sx0:ex] * a + dc * (1.0 - a)
            da[:] = a[:, :, 0] + da * (1.0 - a[:, :, 0])
            drawn += 1
        if not drawn:
            return 0
        if tint != (1.0, 1.0, 1.0):
            acc_c = acc_c * np.array(tint, np.float32)
        size = (x1 - x0, y1 - y0)
        # premultiplied "over" with SIMD uint8 ops: roi = roi * (1 - a) + c
        big_c = cv2.resize(np.clip(acc_c, 0, 255).astype(np.uint8), size,
                           interpolation=cv2.INTER_LINEAR)
        inv_a = cv2.resize(255 - np.clip(acc_a * 255.0, 0, 255).astype(np.uint8), size,
                           interpolation=cv2.INTER_LINEAR)
        roi = frame[y0:y1, x0:x1]
        cv2.multiply(roi, cv2.merge([inv_a, inv_a, inv_a]), dst=roi, scale=1.0 / 255.0)
        cv2.add(roi, big_c, dst=roi)
        return drawn
