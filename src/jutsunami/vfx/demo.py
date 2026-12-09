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
from .fixtures import FixedMaskSegmenter, SceneMaskSegmenter, draw_person
from .manager import EffectManager
from .segmentation import InlineExecutor, SegmentationService

STAGES = {"shadow_clone": None, "unlimited_void": None, "gear_second": None}
KAMEHAMEHA_RELEASE_AT = 1.0  # seconds of charge before the release pose in the scenario


def scenario_observation(move: str, t: float, activated_at: float | None) -> Observation:
    """Constructed landmark sequence: the gesture, then (for some moves) natural follow-through."""
    if move == "kamehameha":
        return fixture("kamehameha", t, "charge" if t < KAMEHAMEHA_RELEASE_AT else "release")
    if move == "gear_second" and activated_at is not None and t > activated_at + 0.2:
        s = math.sin((t - activated_at) * 7.0)
        y = 0.68 - 0.18 * abs(s)
        left, right = (0.25 + 0.04 * s, y), (0.75 - 0.04 * s, y)
        pose = make_pose(wrists=(left, right), elbows=((0.30, 0.55), (0.70, 0.55)))
        return Observation(t, (make_hand(left), make_hand(right)), pose)
    return fixture(move, t, STAGES.get(move))


def run_scenario(move: str, size: tuple[int, int] = (640, 480), fps: float = 30.0,
                 duration: float = 5.5,
                 offsets: tuple[float, ...] = (-0.1, 0.1, 0.3, 0.6, 1.5, 3.2),
                 config: VfxConfig | None = None, seed: int = 0, legacy: bool = False
                 ) -> list[tuple[float, np.ndarray]]:
    """Return [(offset_from_activation, frame)] snapshots. Deterministic for a given seed."""
    config = config or VfxConfig()
    width, height = size
    mask_pose = fixture(move if move != "kamehameha" else "shadow_clone", 0.0, None)
    _, ideal_mask = draw_person(mask_pose, width, height, seed)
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


def combo_observation(t: float) -> Observation:
    """Shadow Clone sign, then a Rasengan that is thrown with a flick, then a Chidori."""
    fingers = {"index", "middle", "ring", "pinky"}
    if t < 0.9:
        return fixture("shadow_clone", t)
    if t < 3.2:
        x = 0.27 if t < 2.9 else 0.27 + 2.2 * (t - 2.9)  # fast flick to the right throws it
        sway = 0.01 * math.sin(t * 3.0)
        hand = make_hand((x, 0.4 + sway), fingers, handedness="Left")
        pose = make_pose(wrists=((x, 0.47 + sway), (0.62, 0.8)),
                         elbows=((0.3, 0.55), (0.62, 0.66)))
        return Observation(t, (hand,), pose)
    if t < 3.8:
        return Observation(t, (), make_pose(wrists=((0.38, 0.8), (0.62, 0.8)),
                                            elbows=((0.36, 0.62), (0.64, 0.62))))
    return fixture("chidori", t)


COMBO_SHOTS = ((0.6, "clones appear"), (2.2, "Rasengan on user and clones"),
               (3.05, "Rasengan thrown"), (4.8, "Chidori on user and clones"))


def run_combo(size: tuple[int, int] = (640, 480), fps: float = 30.0,
              config: VfxConfig | None = None, seed: int = 0) -> list[tuple[str, np.ndarray]]:
    """Real recognizer + gate + effects on a constructed combo sequence (live clones)."""
    config = config or VfxConfig()
    width, height = size
    segmenter = SceneMaskSegmenter()
    service = SegmentationService(config, lambda: segmenter, InlineExecutor())
    manager = EffectManager(config, segmentation=service)
    engine = RecognitionEngine()
    wanted = list(COMBO_SHOTS)
    shots: list[tuple[str, np.ndarray]] = []
    for i in range(int(5.2 * fps)):
        t = i / fps
        obs = combo_observation(t)
        frame, mask = draw_person(obs, width, height, seed)
        segmenter.mask = mask
        manager.observe_frame(frame, obs, t)
        manager.handle_decision(engine.process(obs), t)
        manager.render(frame, obs, t)
        while wanted and t >= wanted[0][0] - 1e-9:
            shots.append((wanted.pop(0)[1], frame.copy()))
    service.close()
    return shots


def _held(decision, move):
    from ..domain import Decision, Evidence
    from ..moves import MOVES
    stage = "release" if move == "kamehameha" else None
    return Decision(AppState.ACTIVATED, activated=MOVES[move],
                    candidate=Evidence(move, 0.9, stage=stage))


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
    combo = run_combo((width, height), config=cfg)
    tiles = [(i, f) for i, (_, f) in enumerate(combo)]
    sheet = contact_sheet(tiles, "combo: live Shadow Clones copy Rasengan and Chidori "
                          "(synthetic fixture, ideal mask)", cols=2)
    for index, (label, _) in enumerate(combo):  # replace the generic tile captions
        row, col = divmod(index, 2)
        tw = int(width * 0.6)
        x0, y0 = col * tw, 28 + row * int(height * 0.6)
        cv2.rectangle(sheet, (x0, y0), (x0 + tw, y0 + 22), (0, 0, 0), -1)
        cv2.putText(sheet, label, (x0 + 6, y0 + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                    (255, 255, 255), 1, cv2.LINE_AA)
    cv2.imwrite(str(args.out / "combo.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print("wrote", args.out / "combo.jpg")
    for move in ("shadow_clone", "kamehameha", "unlimited_void", "gear_second", "rasengan",
                 "chidori"):
        shots = run_scenario(move, (width, height), config=cfg)
        path = args.out / f"{move}.png"
        cv2.imwrite(str(path), contact_sheet(shots, f"{move} (synthetic fixture, ideal mask)"))
        print("wrote", path, f"({len(shots)} snapshots)")
        if args.legacy_compare and move not in ("rasengan", "chidori"):  # no Phase 1 version
            old = run_scenario(move, (width, height), offsets=(0.3, 0.6), legacy=True)
            new = run_scenario(move, (width, height), offsets=(0.3, 0.6), config=cfg)
            pair = [(o, np.hstack([a, b])) for (o, a), (_, b) in zip(old, new, strict=True)]
            cv2.imwrite(str(args.out / f"{move}_before_after.png"),
                        contact_sheet(pair, f"{move}: Phase 1 (left) vs Phase 2 (right)",
                                      cols=1, scale=0.5))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
