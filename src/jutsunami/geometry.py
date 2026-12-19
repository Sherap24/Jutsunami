"""Camera-scale-tolerant geometry helpers."""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import ArrayLike


def distance(a: ArrayLike, b: ArrayLike) -> float:
    x, y = np.asarray(a, dtype=float)[:2]
    u, v = np.asarray(b, dtype=float)[:2]
    return math.hypot(x - u, y - v)


def angle(a: ArrayLike, b: ArrayLike, c: ArrayLike) -> float:
    """Return ABC angle in degrees, safely handling collapsed segments."""
    x, y = np.asarray(b, dtype=float)[:2]
    ax, ay = np.asarray(a, dtype=float)[:2]
    cx, cy = np.asarray(c, dtype=float)[:2]
    ax, ay, cx, cy = ax - x, ay - y, cx - x, cy - y
    denom = math.hypot(ax, ay) * math.hypot(cx, cy)
    if denom < 1e-9:
        return 0.0
    cosine = float((ax * cx + ay * cy) / denom)
    return math.degrees(math.acos(min(max(cosine, -1.0), 1.0)))


def clamp01(value: float) -> float:
    return min(max(float(value), 0.0), 1.0)


def ramp_down(value: float, good: float, bad: float) -> float:
    """1 at/below good, 0 at/above bad."""
    if bad <= good:
        raise ValueError("bad must be greater than good")
    return clamp01((bad - value) / (bad - good))


def ramp_up(value: float, bad: float, good: float) -> float:
    """0 at/below bad, 1 at/above good."""
    if good <= bad:
        raise ValueError("good must be greater than bad")
    return clamp01((value - bad) / (good - bad))


def weighted_mean(values: list[tuple[float, float]]) -> float:
    total = sum(weight for _, weight in values)
    return sum(value * weight for value, weight in values) / total if total else 0.0

