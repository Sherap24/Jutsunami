"""Procedural smoke puffs (frame-time based) used for clone transitions and steam."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from ..compositing import blend_alpha, ease_out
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
                size0=size * float(rng.uniform(0.5, 0.8)), size1=size * float(rng.uniform(1.1, 1.6)),
                t0=now + float(rng.uniform(0.0, 0.18)), life=life * float(rng.uniform(0.8, 1.2)),
                dx=float(rng.uniform(-0.15, 0.15)) * size, dy=-rise * float(rng.uniform(0.6, 1.2)),
                peak=peak,
            ))

    def render(self, frame: np.ndarray, now: float, opacity: float = 1.0,
               tint: tuple[float, float, float] = (1.0, 1.0, 1.0)) -> int:
        drawn = 0
        alive: list[Puff] = []
        n = len(self.sheet.frames)
        for p in self.puffs:
            u = (now - p.t0) / p.life
            if u >= 1.0:
                continue
            alive.append(p)
            if u < 0.0:
                continue
            sprite = self.sheet.frames[min(int(u * n), n - 1)]
            size = max(4, int((p.size0 + (p.size1 - p.size0) * ease_out(u))))
            bgr = cv2.resize(sprite.bgr, (size, size), interpolation=cv2.INTER_LINEAR)
            alpha = cv2.resize(sprite.alpha, (size, size), interpolation=cv2.INTER_LINEAR)
            if tint != (1.0, 1.0, 1.0):
                bgr = np.clip(bgr * np.array(tint, np.float32), 0, 255).astype(np.uint8)
            fade = (1.0 - u) ** 0.7 * min(1.0, u * 8.0 + 0.2) * p.peak * opacity
            cx = p.x + p.dx * u * 3
            cy = p.y + p.dy * u
            if blend_alpha(frame, bgr, alpha, int(cx - size / 2), int(cy - size / 2), fade):
                drawn += 1
        self.puffs = alive
        return drawn
