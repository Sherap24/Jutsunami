"""Measure per-frame effect cost on synthetic scenes (before = Phase 1 draw_effect, after = vfx).

    python -m jutsunami.vfx.benchmark --sizes 640x480,1280x720

Measures CPU time of effect/compositing work only (no camera, no MediaPipe, no window display),
on whatever machine runs it. Results are not a claim about live application frame rate.
"""

from __future__ import annotations

import argparse
import platform
import time

import numpy as np

from ..domain import AppState, Decision, Evidence
from ..moves import MOVES
from ..presentation import draw_effect
from ..synthetic import fixture
from .config import VfxConfig
from .fixtures import FixedMaskSegmenter, draw_person
from .manager import EffectManager
from .segmentation import InlineExecutor, SegmentationService

FPS = 30.0


def _decision(move: str, stage: str | None = None) -> Decision:
    return Decision(AppState.ACTIVATED, Evidence(move, 0.9, stage=stage), MOVES[move])


def _charging() -> Decision:
    return Decision(AppState.RECOGNIZING, Evidence("kamehameha", 0.85, stage="charge"))


def _stats(samples: list[float]) -> tuple[float, float]:
    arr = np.asarray(samples) * 1000.0
    return float(arr.mean()), float(np.percentile(arr, 95))


def measure(scenario: str, size: tuple[int, int], quality: str) -> tuple[float, float]:
    width, height = size
    cfg = VfxConfig(quality=quality)
    stage = "charge" if scenario.startswith("kamehameha") else None
    label = "kamehameha" if scenario.startswith("kamehameha") else "shadow_clone"
    obs = fixture(label, 0.0, stage)
    frame, mask = draw_person(obs, width, height)
    service = SegmentationService(cfg, lambda: FixedMaskSegmenter(mask), InlineExecutor())
    manager = EffectManager(cfg, segmentation=service)
    samples: list[float] = []
    windows = {  # (start_s, end_s) measured window per scenario
        "shadow_clone_transition": (0.0, 0.7), "shadow_clone_hold": (1.0, 3.0),
        "kamehameha_charge": (0.3, 1.0), "kamehameha_beam": (1.0, 2.4),
        "unlimited_void": (0.0, 3.4), "gear_second": (0.0, 2.9), "idle": (0.0, 2.0),
    }
    start, end = windows[scenario]
    manager.observe_frame(frame, obs, -0.2)
    move = {"shadow_clone_transition": "shadow_clone", "shadow_clone_hold": "shadow_clone",
            "kamehameha_charge": "kamehameha", "kamehameha_beam": "kamehameha"}.get(scenario,
                                                                                 scenario)
    for i in range(int(FPS * (end + 0.2))):
        t = i / FPS
        work = frame.copy()
        # Event dispatch is untimed: in the app, segmentation runs on a worker thread and effect
        # spawning is a one-off cost. Per-frame observe + render is what is measured.
        if scenario not in ("idle",):
            if scenario == "kamehameha_charge" and t < 1.0:
                manager.handle_decision(_charging(), t)
            elif scenario == "kamehameha_beam":
                if i == 0:
                    manager.handle_decision(_charging(), t)
                elif abs(t - 1.0) < 0.5 / FPS:
                    manager.handle_decision(_decision("kamehameha", "release"), t)
            elif i == 0 and scenario in ("shadow_clone_transition", "shadow_clone_hold",
                                         "unlimited_void", "gear_second"):
                manager.handle_decision(_decision(move), t)
        t0 = time.perf_counter()
        manager.observe_frame(work, obs, t)
        manager.render(work, obs, t)
        dt = time.perf_counter() - t0
        if start <= t <= end:
            samples.append(dt)
    return _stats(samples)


def measure_cutout(size: tuple[int, int], runs: int = 8) -> float:
    """Mean ms for mask gating + connected components + cutout (runs on a worker thread in the app)."""
    width, height = size
    frame, mask = draw_person(fixture("shadow_clone", 0.0), width, height)
    cfg = VfxConfig()
    from .segmentation import extract_cutout
    samples = []
    for _ in range(runs):
        t0 = time.perf_counter()
        extract_cutout(frame, mask, cfg)
        samples.append(time.perf_counter() - t0)
    return _stats(samples)[0]


def measure_legacy(size: tuple[int, int]) -> tuple[float, float]:
    width, height = size
    frame, _ = draw_person(fixture("shadow_clone", 0.0), width, height)
    decision = _decision("shadow_clone")
    samples = []
    for i in range(int(FPS * 1.2)):
        work = frame.copy()
        t0 = time.perf_counter()
        draw_effect(work, decision, i / FPS)
        samples.append(time.perf_counter() - t0)
    return _stats(samples)


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark VFX per-frame cost")
    parser.add_argument("--sizes", default="320x240,640x480,1280x720,1920x1080")
    parser.add_argument("--quality", default="full,low")
    args = parser.parse_args()
    print(f"machine: {platform.platform()} | python {platform.python_version()} | "
          f"cpu count {__import__('os').cpu_count()}")
    print("mean / p95 milliseconds per frame (effect work only, 30 fps timeline)\n")
    scenarios = ["idle", "shadow_clone_transition", "shadow_clone_hold", "kamehameha_charge",
                 "kamehameha_beam", "unlimited_void", "gear_second"]
    for size_text in args.sizes.split(","):
        size = tuple(int(v) for v in size_text.lower().split("x"))
        print(f"### {size_text}  (mask gating + cutout, off-thread in app: "
              f"{measure_cutout(size):.1f} ms, once per activation)")
        print("| scenario | legacy (Phase 1) | " + " | ".join(
            f"vfx {q}" for q in args.quality.split(",")) + " |")
        print("|---|---|" + "---|" * len(args.quality.split(",")))
        legacy = measure_legacy(size)
        for scenario in scenarios:
            cells = []
            for q in args.quality.split(","):
                mean, p95 = measure(scenario, size, q)
                cells.append(f"{mean:.2f} / {p95:.2f}")
            leg = f"{legacy[0]:.2f} / {legacy[1]:.2f}" if scenario != "idle" else "n/a"
            print(f"| {scenario} | {leg} | " + " | ".join(cells) + " |")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
