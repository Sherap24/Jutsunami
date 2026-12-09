"""Deterministic landmark fixtures for logic tests; not real-world training data."""

from __future__ import annotations

import numpy as np

from .domain import Hand, Observation
from .features import FINGER_CHAINS


def make_hand(
    center: tuple[float, float],
    extended: set[str] | None = None,
    scale: float = 0.12,
    handedness: str = "Unknown",
    fingers_down: bool = False,
) -> Hand:
    """Create a simple articulated hand skeleton for controlled software tests."""
    extended = extended or set()
    cx, cy = center
    points = np.zeros((21, 3), dtype=float)
    points[0, :2] = (cx, cy + 0.55 * scale)
    bases = {"thumb": -0.58, "index": -0.35, "middle": -0.1, "ring": 0.18, "pinky": 0.44}
    for name, (mcp, pip, dip, tip) in FINGER_CHAINS.items():
        offset = bases[name] * scale
        points[mcp, :2] = (cx + offset, cy + (0.05 if name == "thumb" else 0.0) * scale)
        if name in extended:
            lean = (-0.18 if name == "thumb" else 0.0) * scale
            points[pip, :2] = (cx + offset + lean, cy - 0.3 * scale)
            points[dip, :2] = (cx + offset + 2 * lean, cy - 0.62 * scale)
            points[tip, :2] = (cx + offset + 3 * lean, cy - 0.96 * scale)
        else:
            direction = -1.0 if offset > 0 else 1.0
            points[pip, :2] = (cx + offset, cy - 0.18 * scale)
            points[dip, :2] = (cx + offset + direction * 0.22 * scale, cy - 0.03 * scale)
            points[tip, :2] = (cx + offset + direction * 0.2 * scale, cy + 0.2 * scale)
    if fingers_down:  # mirror vertically about the centre: wrist above, fingertips below
        points[:, 1] = 2 * cy - points[:, 1]
    return Hand(points, handedness)


def make_pose(
    wrists: tuple[tuple[float, float], tuple[float, float]] = ((0.35, 0.58), (0.65, 0.58)),
    elbows: tuple[tuple[float, float], tuple[float, float]] = ((0.32, 0.48), (0.68, 0.48)),
) -> np.ndarray:
    pose = np.zeros((33, 4), dtype=float)
    pose[:, 3] = 0.0
    coordinates = {
        0: (0.5, 0.2), 11: (0.4, 0.36), 12: (0.6, 0.36),
        13: elbows[0], 14: elbows[1], 15: wrists[0], 16: wrists[1],
        23: (0.43, 0.7), 24: (0.57, 0.7), 25: (0.4, 0.9), 26: (0.6, 0.9),
    }
    for index, (x, y) in coordinates.items():
        pose[index] = (x, y, 0.0, 1.0)
    return pose


def fixture(label: str, timestamp_s: float = 0.0, stage: str | None = None) -> Observation:
    if label == "shadow_clone":
        hands = (
            make_hand((0.47, 0.48), {"index", "middle"}, handedness="Left"),
            make_hand((0.53, 0.48), {"index", "middle"}, handedness="Right"),
        )
        return Observation(timestamp_s, hands, make_pose())
    if label == "unlimited_void":
        return Observation(timestamp_s, (make_hand((0.53, 0.29), {"index"}),), make_pose())
    if label == "gear_second":
        hands = (make_hand((0.25, 0.68)), make_hand((0.75, 0.68)))
        return Observation(timestamp_s, hands, make_pose(wrists=((0.25, 0.68), (0.75, 0.68))))
    if label == "kamehameha" and stage == "charge":
        hands = (
            make_hand((0.72, 0.58), {"index", "middle", "ring", "pinky"}, scale=0.1),
            make_hand((0.77, 0.58), {"index", "middle", "ring", "pinky"}, scale=0.1),
        )
        return Observation(timestamp_s, hands, make_pose(wrists=((0.72, 0.58), (0.77, 0.58))))
    if label == "kamehameha" and stage == "release":
        hands = (
            make_hand((0.47, 0.43), {"index", "middle", "ring", "pinky"}, scale=0.1),
            make_hand((0.53, 0.43), {"index", "middle", "ring", "pinky"}, scale=0.1),
        )
        pose = make_pose(wrists=((0.47, 0.43), (0.53, 0.43)), elbows=((0.44, 0.40), (0.56, 0.40)))
        return Observation(timestamp_s, hands, pose)
    if label == "rasengan":
        hand = make_hand((0.27, 0.4), {"index", "middle", "ring", "pinky"}, handedness="Left")
        pose = make_pose(wrists=((0.27, 0.47), (0.62, 0.8)), elbows=((0.3, 0.55), (0.62, 0.66)))
        return Observation(timestamp_s, (hand,), pose)
    if label == "chidori":
        open_hand = make_hand((0.66, 0.7), {"index", "middle", "ring", "pinky"},
                              handedness="Right", fingers_down=True)
        grip = make_hand((0.66, 0.6), handedness="Left")
        pose = make_pose(wrists=((0.64, 0.62), (0.66, 0.63)), elbows=((0.5, 0.58), (0.72, 0.52)))
        return Observation(timestamp_s, (open_hand, grip), pose)
    if label == "unknown":
        return Observation(timestamp_s, (make_hand((0.15, 0.82), {"thumb", "pinky"}),), None)
    raise ValueError(f"unknown synthetic fixture: {label}/{stage}")

