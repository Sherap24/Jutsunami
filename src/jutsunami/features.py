"""Interpretable hand and pose features used by rule recognizers."""

from __future__ import annotations

import numpy as np

from .domain import Hand, Observation
from .geometry import angle, distance, ramp_down, ramp_up

FINGER_CHAINS = {
    "thumb": (1, 2, 3, 4),
    "index": (5, 6, 7, 8),
    "middle": (9, 10, 11, 12),
    "ring": (13, 14, 15, 16),
    "pinky": (17, 18, 19, 20),
}


def palm_size(hand: Hand) -> float:
    return max(distance(hand.landmarks[0], hand.landmarks[9]), 1e-4)


def finger_extension(hand: Hand, finger: str) -> float:
    """Continuous straightness plus tip reach, invariant to image orientation."""
    mcp, pip, dip, tip = FINGER_CHAINS[finger]
    points = hand.landmarks
    straight = min(
        ramp_up(angle(points[mcp], points[pip], points[dip]), 100, 165),
        ramp_up(angle(points[pip], points[dip], points[tip]), 100, 160),
    )
    reach = ramp_up(distance(points[0], points[tip]) / palm_size(hand), 1.05, 1.75)
    return 0.65 * straight + 0.35 * reach


def finger_scores(hand: Hand) -> dict[str, float]:
    return {name: finger_extension(hand, name) for name in FINGER_CHAINS}


def fist_score(hand: Hand) -> float:
    scores = finger_scores(hand)
    return float(np.mean([1.0 - scores[name] for name in ("index", "middle", "ring", "pinky")]))


def point_score(hand: Hand) -> float:
    scores = finger_scores(hand)
    curled = np.mean([1.0 - scores[name] for name in ("middle", "ring", "pinky")])
    return float(0.65 * scores["index"] + 0.35 * curled)


def two_finger_score(hand: Hand) -> float:
    scores = finger_scores(hand)
    curled = np.mean([1.0 - scores[name] for name in ("ring", "pinky")])
    # Both conditions must hold: an open palm (nothing curled) is not a two-finger sign.
    return float(min(0.5 * (scores["index"] + scores["middle"]), curled))


def open_hand_score(hand: Hand) -> float:
    """All four fingers extended; dominated by the least extended finger, so a two-finger or
    pointing hand is not open."""
    values = [finger_extension(hand, name) for name in ("index", "middle", "ring", "pinky")]
    return float(0.25 * np.mean(values) + 0.75 * min(values))


def palm_direction(hand: Hand) -> np.ndarray:
    """Unit 2D vector from the wrist to the middle-finger knuckle (image y points down)."""
    vector = hand.landmarks[9, :2] - hand.landmarks[0, :2]
    norm = float(np.linalg.norm(vector))
    return vector / norm if norm > 1e-6 else np.array([0.0, -1.0])


def hand_center(hand: Hand) -> np.ndarray:
    return np.mean(hand.landmarks[[0, 5, 9, 13, 17], :2], axis=0)


def hand_scale(hand: Hand) -> float:
    wrist_to_middle = distance(hand.landmarks[0], hand.landmarks[9])
    palm_width = distance(hand.landmarks[5], hand.landmarks[17])
    return max(wrist_to_middle, palm_width)


def torso_scale(observation: Observation) -> float:
    if observation.pose is not None:
        shoulders = distance(observation.pose[11], observation.pose[12])
        if shoulders > 0.04:
            return shoulders
    if len(observation.hands) >= 2:
        return max(np.mean([hand_scale(hand) for hand in observation.hands]) * 3.0, 0.15)
    return 0.3


def visibility(observation: Observation, indices: tuple[int, ...]) -> float:
    if observation.pose is None:
        return 0.0
    return float(np.mean(observation.pose[list(indices), 3]))


def elbow_extension(observation: Observation, side: str) -> float:
    if observation.pose is None:
        return 0.0
    shoulder, elbow, wrist = (11, 13, 15) if side == "left" else (12, 14, 16)
    elbow_angle = angle(
        observation.pose[shoulder], observation.pose[elbow], observation.pose[wrist]
    )
    return ramp_up(elbow_angle, 90, 165)


def near(value: float, target: float, tolerance: float) -> float:
    return ramp_down(abs(value - target), tolerance * 0.25, tolerance)

