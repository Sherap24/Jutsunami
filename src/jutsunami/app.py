"""Interactive desktop application."""

from __future__ import annotations

import json
import time
from pathlib import Path

from .domain import AppState, Decision
from .engine import RecognitionEngine
from .presentation import draw_effect, draw_hud, draw_landmarks
from .tracking import HolisticTracker, TrackerUnavailable


def _log_event(path: Path, decision: Decision, timestamp: float) -> None:
    if decision.activated is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    event = {"timestamp_unix": time.time(), "monotonic_s": timestamp,
             "move_id": decision.activated.id, "move": decision.activated.name,
             "franchise": decision.activated.franchise,
             "heuristic_score": decision.candidate.score if decision.candidate else None}
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event) + "\n")


def run(camera: int = 0, log_path: Path = Path("logs/events.jsonl")) -> int:
    import cv2

    capture = cv2.VideoCapture(camera)
    if not capture.isOpened():
        capture.release()
        print(f"Error: camera {camera} could not be opened. Check permissions or use --camera N.")
        return 2
    engine = RecognitionEngine()
    enabled, landmarks_enabled, effects_enabled = True, True, True
    effect_started = -10.0
    effect_decision: Decision | None = None
    last_time = time.monotonic()
    fps = 0.0
    try:
        with HolisticTracker() as tracker:
            while True:
                ok, frame = capture.read()
                if not ok or frame is None:
                    print("Error: camera stopped returning frames.")
                    return 3
                frame = cv2.flip(frame, 1)
                now = time.monotonic()
                observation = tracker.process(frame, now)
                decision = engine.process(observation, enabled)
                delta = max(now - last_time, 1e-6)
                fps = 0.9 * fps + 0.1 * (1.0 / delta) if fps else 1.0 / delta
                last_time = now
                if decision.state == AppState.ACTIVATED:
                    effect_started = now
                    effect_decision = decision
                    _log_event(log_path, decision, now)
                if landmarks_enabled:
                    draw_landmarks(frame, observation)
                if effects_enabled:
                    draw_effect(frame, effect_decision or decision, now - effect_started)
                draw_hud(frame, decision, fps, enabled)
                cv2.imshow("Jutsunami", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    return 0
                if key == ord(" "):
                    enabled = not enabled
                elif key == ord("r"):
                    engine.reset()
                elif key == ord("l"):
                    landmarks_enabled = not landmarks_enabled
                elif key == ord("e"):
                    effects_enabled = not effects_enabled
    except TrackerUnavailable as exc:
        print(f"Error: {exc}")
        return 4
    finally:
        capture.release()
        cv2.destroyAllWindows()

