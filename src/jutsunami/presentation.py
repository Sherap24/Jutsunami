"""OpenCV overlay and original procedural effects."""

from __future__ import annotations

import math

import numpy as np

from .domain import AppState, Decision, Observation

HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15),
    (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17),
)
POSE_CONNECTIONS = (
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24),
    (23, 24), (23, 25), (25, 27), (24, 26), (26, 28),
)


def _pixel(point: np.ndarray, width: int, height: int) -> tuple[int, int]:
    return int(point[0] * width), int(point[1] * height)


def draw_landmarks(frame: np.ndarray, observation: Observation) -> None:
    import cv2

    height, width = frame.shape[:2]
    for hand in observation.hands:
        for start, end in HAND_CONNECTIONS:
            cv2.line(frame, _pixel(hand.landmarks[start], width, height),
                     _pixel(hand.landmarks[end], width, height), (90, 235, 190), 2, cv2.LINE_AA)
        for point in hand.landmarks:
            cv2.circle(frame, _pixel(point, width, height), 3, (255, 255, 255), -1, cv2.LINE_AA)
    if observation.pose is not None:
        for start, end in POSE_CONNECTIONS:
            if observation.pose[start, 3] > 0.45 and observation.pose[end, 3] > 0.45:
                cv2.line(
                    frame,
                    _pixel(observation.pose[start], width, height),
                    _pixel(observation.pose[end], width, height),
                    (230, 170, 80),
                    2,
                    cv2.LINE_AA,
                )


def draw_effect(frame: np.ndarray, decision: Decision, elapsed_s: float) -> None:
    """Draw an original expanding energy lattice; no franchise assets are used."""
    import cv2

    if decision.activated is None or elapsed_s > 1.2:
        return
    height, width = frame.shape[:2]
    center = (width // 2, height // 2)
    color = decision.activated.color_bgr
    phase = min(elapsed_s / 1.2, 1.0)
    overlay = frame.copy()
    for index in range(5):
        radius = int((40 + index * 38) * (0.3 + phase))
        cv2.circle(overlay, center, radius, color, max(1, 5 - index), cv2.LINE_AA)
    for index in range(12):
        angle = index * math.tau / 12 + elapsed_s * 1.8
        length = int(min(width, height) * (0.18 + phase * 0.28))
        end = (int(center[0] + math.cos(angle) * length), int(center[1] + math.sin(angle) * length))
        cv2.line(overlay, center, end, color, 2, cv2.LINE_AA)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)


def draw_hud(frame: np.ndarray, decision: Decision, fps: float, enabled: bool,
             status: str = "") -> None:
    import cv2

    height, width = frame.shape[:2]
    cv2.rectangle(frame, (0, 0), (width, 112), (12, 16, 25), -1)
    state_color = {
        AppState.READY: (110, 220, 130), AppState.RECOGNIZING: (50, 210, 255),
        AppState.ACTIVATED: (255, 210, 90), AppState.COOLDOWN: (180, 180, 180),
        AppState.PAUSED: (130, 130, 220),
    }[decision.state]
    cv2.putText(frame, f"JUTSUNAMI  |  {decision.state.value.upper()}", (18, 29),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, state_color, 2, cv2.LINE_AA)
    if decision.activated:
        line = f"{decision.activated.franchise}  /  {decision.activated.name}"
    elif decision.candidate:
        move_name = decision.candidate.move_id.replace("_", " ").title()
        line = f"Candidate: {move_name}  |  heuristic evidence {decision.candidate.score:.0%}"
    else:
        line = decision.message
    cv2.putText(
        frame, line, (18, 59), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (235, 235, 240), 1,
        cv2.LINE_AA,
    )
    cv2.putText(frame, f"{decision.message}  |  {fps:.1f} FPS{status}", (18, 86),
                cv2.FONT_HERSHEY_SIMPLEX, 0.48, (175, 185, 200), 1, cv2.LINE_AA)
    controls = "SPACE recognition  R reset  L landmarks  E effects  V vfx quality  C record  Q quit"
    cv2.putText(frame, controls, (18, height - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.43,
                (210, 210, 215) if enabled else (150, 150, 180), 1, cv2.LINE_AA)

