"""MediaPipe landmark extraction with no import-time camera side effects."""

from __future__ import annotations

import logging
import time
from typing import Any

import numpy as np

from .domain import Hand, Observation


class TrackerUnavailable(RuntimeError):
    pass


class HolisticTracker:
    """CPU MediaPipe Holistic adapter producing the project's neutral domain objects."""

    def __init__(
        self,
        detection_confidence: float = 0.55,
        tracking_confidence: float = 0.55,
        *,
        pose_hands: bool = True,
    ) -> None:
        try:
            import mediapipe as mp
        except ImportError as exc:
            message = "MediaPipe is missing; install with `pip install -e .[vision]`"
            raise TrackerUnavailable(message) from exc
        self._mp = mp
        if pose_hands:
            try:
                from .pose_hands import build_pose_hands

                self._model = build_pose_hands(detection_confidence, tracking_confidence)
                return
            except (ImportError, OSError, AttributeError, RuntimeError, ValueError) as exc:
                logging.getLogger(__name__).warning("Using stock Holistic tracker: %s", exc)
        try:
            self._model = mp.solutions.holistic.Holistic(
                static_image_mode=False,
                model_complexity=1,
                smooth_landmarks=True,
                refine_face_landmarks=False,
                min_detection_confidence=detection_confidence,
                min_tracking_confidence=tracking_confidence,
            )
        except (AttributeError, RuntimeError, OSError, ValueError) as exc:
            raise TrackerUnavailable(f"Unable to initialize MediaPipe Holistic: {exc}") from exc

    @staticmethod
    def _hand(landmark_list: Any, handedness: str) -> Hand | None:
        if landmark_list is None:
            return None
        points = np.array([[p.x, p.y, p.z] for p in landmark_list.landmark], dtype=float)
        return Hand(points, handedness)

    def process(self, frame_bgr: np.ndarray, timestamp_s: float | None = None) -> Observation:
        import cv2

        if frame_bgr is None or frame_bgr.ndim != 3:
            raise ValueError("frame must be a BGR image")
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        result = self._model.process(rgb)
        hands = tuple(
            hand
            for hand in (
                self._hand(result.left_hand_landmarks, "Left"),
                self._hand(result.right_hand_landmarks, "Right"),
            )
            if hand is not None
        )
        pose = None
        if result.pose_landmarks is not None:
            pose = np.array(
                [[p.x, p.y, p.z, p.visibility] for p in result.pose_landmarks.landmark],
                dtype=float,
            )
        height, width = frame_bgr.shape[:2]
        timestamp = timestamp_s if timestamp_s is not None else time.monotonic()
        return Observation(timestamp, hands, pose, (width, height))

    def close(self) -> None:
        self._model.close()

    def __enter__(self) -> HolisticTracker:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

