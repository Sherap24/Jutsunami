"""Deterministic synthetic scenes (drawn person + exact mask + matching landmarks).

Used by tests, the demo, and the benchmark so effects can be evaluated without a webcam.
These are NOT real footage: segmentation here is an ideal mask, and landmarks are constructed.
"""

from __future__ import annotations

import cv2
import numpy as np

from ..domain import Observation
from ..features import hand_center

SKIN, HAIR, SHIRT, SLEEVE = (150, 190, 235), (40, 30, 30), (60, 90, 200), (50, 70, 160)
EYE, MOUTH = (30, 220, 30), (40, 40, 220)  # distinctive colors so cloned pixels are recognisable


def draw_background(width: int, height: int, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    y = np.linspace(0, 1, height, dtype=np.float32)[:, None, None]
    base = np.array([90, 70, 50], np.float32) * (1 - y) + np.array([40, 60, 40], np.float32) * y
    img = np.broadcast_to(base, (height, width, 3)).copy()
    img += rng.normal(0, 4, img.shape).astype(np.float32)
    frame = np.clip(img, 0, 255).astype(np.uint8)
    step = max(width // 16, 8)
    for x in range(0, width, step):
        cv2.line(frame, (x, 0), (x, height), (110, 110, 110), 1)
    for yy in range(0, height, step):
        cv2.line(frame, (0, yy), (width, yy), (110, 110, 110), 1)
    return frame


def draw_person(obs: Observation, width: int, height: int, seed: int = 0
                ) -> tuple[np.ndarray, np.ndarray]:
    """Draw a person from pose/hands; returns (frame_bgr, mask float32)."""
    frame = draw_background(width, height, seed)
    mask = np.zeros((height, width), np.uint8)
    pose = obs.pose
    if pose is None:
        return frame, mask.astype(np.float32)

    def pt(i):
        return (int(pose[i, 0] * width), int(pose[i, 1] * height))

    ls, rs, lh, rh, nose = pt(11), pt(12), pt(23), pt(24), pt(0)
    shoulder_w = abs(rs[0] - ls[0])
    head_r = max(int(0.5 * shoulder_w), 6)

    def both(draw):
        draw(frame, True)
        draw(mask, False)

    def torso(img, colored):
        poly = np.array([ls, rs, (rh[0] + 12, height), (lh[0] - 12, height)], np.int32)
        cv2.fillPoly(img, [poly], SHIRT if colored else 255)

    def neck(img, colored):
        cv2.line(img, nose, ((ls[0] + rs[0]) // 2, (ls[1] + rs[1]) // 2),
                 SKIN if colored else 255, max(head_r // 2, 2))

    def head(img, colored):
        cv2.circle(img, nose, head_r, SKIN if colored else 255, -1)
        if colored:
            cv2.ellipse(img, nose, (head_r, head_r), 0, 180, 360, HAIR, -1)
            for dx in (-0.35, 0.35):
                cv2.circle(img, (nose[0] + int(dx * head_r), nose[1] - int(0.1 * head_r)),
                           max(head_r // 8, 1), EYE, -1)
            cv2.line(img, (nose[0] - head_r // 3, nose[1] + head_r // 2),
                     (nose[0] + head_r // 3, nose[1] + head_r // 2), MOUTH, max(head_r // 10, 1))

    def arms(img, colored):
        for a, b, c in ((11, 13, 15), (12, 14, 16)):
            for p, q in ((a, b), (b, c)):
                cv2.line(img, pt(p), pt(q), SLEEVE if colored else 255, max(int(0.035 * height), 3))

    def hands(img, colored):
        for hand in obs.hands:
            cx, cy = hand_center(hand)
            cv2.circle(img, (int(cx * width), int(cy * height)), max(int(0.03 * height), 3),
                       SKIN if colored else 255, -1)

    for part in (torso, neck, arms, head, hands):
        both(part)
    return frame, cv2.GaussianBlur(mask, (0, 0), 1.2).astype(np.float32) / 255.0


class FixedMaskSegmenter:
    """Test double returning a prepared mask (an ideal segmentation, resampled to the frame)."""

    def __init__(self, mask: np.ndarray) -> None:
        self._mask = mask
        self.calls = 0

    def segment(self, frame_bgr: np.ndarray) -> np.ndarray:
        self.calls += 1
        h, w = frame_bgr.shape[:2]
        if self._mask.shape != (h, w):
            return cv2.resize(self._mask, (w, h), interpolation=cv2.INTER_LINEAR)
        return self._mask

    def close(self) -> None:
        pass


class SceneMaskSegmenter:
    """Test double whose mask is set by the caller for each frame (moving synthetic person)."""

    def __init__(self) -> None:
        self.mask: np.ndarray | None = None
        self.calls = 0

    def segment(self, frame_bgr: np.ndarray) -> np.ndarray:
        self.calls += 1
        if self.mask is None:
            raise RuntimeError("no mask set")
        return self.mask

    def close(self) -> None:
        pass
