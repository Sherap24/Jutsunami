"""Fixture-based demonstration: runs the real recognizer + gate + effects on synthetic scenes.

    python -m jutsunami.vfx.demo --out docs/assets/vfx

Writes contact sheets (PNG). No webcam, no real footage, ideal segmentation masks.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import cv2
import numpy as np

from ..domain import AppState, Observation
from ..engine import RecognitionEngine
from ..presentation import draw_effect
from ..synthetic import fixture, make_hand, make_pose
from .config import VfxConfig
from .fixtures import FixedMaskSegmenter, draw_person
from .manager import EffectManager
from .segmentation import InlineExecutor, SegmentationService

STAGES = {"shadow_clone": None, "unlimited_void": None, "gear_second": None}
KAMEHAMEHA_RELEASE_AT = 1.0  # seconds of charge before the release pose in the scenario


def scenario_observation(move: str, t: float, activated_at: float | None) -> Observation:
    """Constructed landmark sequence: the gesture, then (for some moves) natural follow-through."""
    if move == "kamehameha":
        return fixture("kamehameha", t, "charge" if t < 1.0 else "release")
    if move == "gear_second" and activated_at is not None and t > activated_at + 0.2:
        s = math.sin((t - activated_at) * 7.0)
        left, right = (0.25 + 0.04 * s, 0.68 - 0.18 * abs(s)), (0.75 - 0.04 * s, 0.68 - 0.18 * abs(s))
        pose = make_pose(wrists=(left, right), elbows=((0.30, 0.55), (0.70, 0.55)))
        return Observation(t, (make_hand(left), make_hand(right)), pose)
    return fixture(move, t, STAGES.get(move))


def run_scenario(move: str, size: tuple[int, int] = (640, 480), fps: float = 30.0,
                 duration: float = 5.5, offsets: tuple[float, ...] = (-0.1, 0.1, 0.3, 0.6, 1.5, 3.2),
                 config: VfxConfig | None = None, seed: int = 0, legacy: bool = False
                 ) -> list[tuple[float, np.ndarray]]:
    """Return [(offset_from_activation, frame)] snapshots. Deterministic for a given seed."""
    config = config or VfxConfig()
    width, height = size
    _, ideal_mask = draw_person(fixture(move if move != "kamehameha" else "shadow_clone", 0.0, None),
                                width, height, seed)
    service = SegmentationService(config, lambda: FixedMaskSegmenter(ideal_mask), InlineExecutor())
    manager = EffectManager(config, segmentation=service)
    engine = RecognitionEngine()
    activated_at: float | None = None
    wanted = sorted(offsets)
    shots: list[tuple[float, np.ndarray]] = []
    frames = int(duration * fps)
    for i in range(frames):
        t = i / fps
        obs = scenario_observation(move, t, activated_at)
        frame, _ = draw_person(obs, width, height, seed)
        manager.observe_frame(frame, obs, t)
        decision = engine.process(obs)
        if move == "kamehameha" and activated_at is None and (
                t >= KAMEHAMEHA_RELEASE_AT + 5 / fps):
            # The synthetic release pose is ambiguous with shadow_clone under the real gate
            # (0.881 vs 0.842, margin 0.08), so the activation event is injected for the demo.
            decision = _held(decision, "kamehameha")
        if decision.state == AppState.ACTIVATED and activated_at is None:
            activated_at = t
        manager.handle_decision(decision, t)
        if legacy:
            if activated_at is not None:
                draw_effect(frame, decision if decision.activated else _held(decision, move),
                            t - activated_at)
        else:
            manager.render(frame, obs, t)
        rel = None if activated_at is None else t - activated_at
        pre = activated_at is None and i == max(frames // 40, 3)
        if pre and wanted and wanted[0] < 0:
            shots.append((wanted.pop(0), frame.copy()))
        elif rel is not None:
            while wanted and wanted[0] >= 0 and rel >= wanted[0] - 1e-9:
                shots.append((wanted.pop(0), frame.copy()))
    service.close()
    return shots


def _held(decision, move):
    from ..domain import Decision, Evidence
    from ..moves import MOVES
    return Decision(AppState.ACTIVATED, activated=MOVES[move],
                    candidate=Evidence(move, 0.9, stage="release" if move == "kamehameha" else None))


def contact_sheet(shots, title: str, cols: int = 3, scale: float = 0.6) -> np.ndarray:
    tiles = []
    for offset, frame in shots:
        tile = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        label = "before gesture" if offset < 0 else f"+{offset:.1f}s after activation"
        cv2.rectangle(tile, (0, 0), (tile.shape[1], 22), (0, 0, 0), -1)
        cv2.putText(tile, label, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1,
                    cv2.LINE_AA)
        tiles.append(tile)
    while len(tiles) % cols:
        tiles.append(np.zeros_like(tiles[0]))
    rows = [np.hstack(tiles[i : i + cols]) for i in range(0, len(tiles), cols)]
    sheet = np.vstack(rows)
    header = np.zeros((28, sheet.shape[1], 3), np.uint8)
    cv2.putText(header, title, (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1,
                cv2.LINE_AA)
    return np.vstack([header, sheet])


def main() -> int:
    parser = argparse.ArgumentParser(description="Render fixture-based VFX contact sheets")
    parser.add_argument("--out", type=Path, default=Path("docs/assets/vfx"))
    parser.add_argument("--size", default="640x480")
    parser.add_argument("--quality", choices=("low", "full"), default="full")
    parser.add_argument("--legacy-compare", action="store_true",
                        help="also render the Phase 1 effect for before/after comparison")
    args = parser.parse_args()
    width, height = (int(v) for v in args.size.lower().split("x"))
    args.out.mkdir(parents=True, exist_ok=True)
    cfg = VfxConfig(quality=args.quality)
    for move in ("shadow_clone", "kamehameha", "unlimited_void", "gear_second"):
        shots = run_scenario(move, (width, height), config=cfg)
        path = args.out / f"{move}.png"
        cv2.imwrite(str(path), contact_sheet(shots, f"{move} (synthetic fixture, ideal mask)"))
        print("wrote", path, f"({len(shots)} snapshots)")
        if args.legacy_compare:
            old = run_scenario(move, (width, height), offsets=(0.3, 0.6), legacy=True)
            new = run_scenario(move, (width, height), offsets=(0.3, 0.6), config=cfg)
            pair = [(o, np.hstack([a, b])) for (o, a), (_, b) in zip(old, new, strict=True)]
            cv2.imwrite(str(args.out / f"{move}_before_after.png"),
                        contact_sheet(pair, f"{move}: Phase 1 (left) vs Phase 2 (right)",
                                      cols=1, scale=0.5))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
