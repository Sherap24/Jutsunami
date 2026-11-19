"""Lightweight per-stage frame-time profiling (measured, never assumed)."""

from __future__ import annotations

import time
from collections import defaultdict

import numpy as np


class PerfStats:
    def __init__(self) -> None:
        self._samples: dict[str, list[float]] = defaultdict(list)

    def add(self, stage: str, seconds: float) -> None:
        self._samples[stage].append(seconds)

    class _Timer:
        def __init__(self, stats: PerfStats, stage: str) -> None:
            self.stats, self.stage = stats, stage

        def __enter__(self) -> None:
            self.t0 = time.perf_counter()

        def __exit__(self, *_: object) -> None:
            self.stats.add(self.stage, time.perf_counter() - self.t0)

    def timer(self, stage: str) -> PerfStats._Timer:
        return PerfStats._Timer(self, stage)

    def summary(self) -> dict[str, dict[str, float]]:
        out = {}
        for stage, values in self._samples.items():
            arr = np.asarray(values) * 1000.0
            out[stage] = {"frames": float(arr.size), "mean_ms": float(arr.mean()),
                          "p95_ms": float(np.percentile(arr, 95)), "max_ms": float(arr.max())}
        return out

    def format(self) -> str:
        lines = ["stage            frames   mean_ms   p95_ms   max_ms"]
        for stage, s in self.summary().items():
            lines.append(f"{stage:<16}{int(s['frames']):>7}{s['mean_ms']:>10.2f}{s['p95_ms']:>9.2f}"
                         f"{s['max_ms']:>9.2f}")
        return "\n".join(lines)
