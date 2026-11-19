"""Camera-scale-tolerant geometry helpers."""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import ArrayLike


def distance(a: ArrayLike, b: ArrayLike) -> float:
    return float(np.linalg.norm(np.asarray(a, dtype=float)[:2] - np.asarray(b, dtype=float)[:2]))


def angle(a: ArrayLike, b: ArrayLike, c: ArrayLike) -> float:
    """Return ABC angle in degrees, safely handling collapsed segments."""
    va = np.asarray(a, dtype=float)[:2] - np.asarray(b, dtype=float)[:2]
    vc = np.asarray(c, dtype=float)[:2] - np.asarray(b, dtype=float)[:2]
    denom = np.linalg.norm(va) * np.linalg.norm(vc)
    if denom < 1e-9:
        return 0.0
    cosine = float(np.clip(np.dot(va, vc) / denom, -1.0, 1.0))
    return math.degrees(math.acos(cosine))


def clamp01(value: float) -> float:
    return float(np.clip(value, 0.0, 1.0))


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

