"""Interactive desktop application."""

from __future__ import annotations

import json
import time
from pathlib import Path

from .camera import open_camera
from .domain import AppState, Decision
from .engine import RecognitionEngine
from .presentation import draw_effect, draw_hud, draw_landmarks
from .recording import Recorder
from .tracking import HolisticTracker, TrackerUnavailable
from .vfx import EffectManager, VfxConfig
from .vfx.perf import PerfStats
from .vfx.segmentation import SegmentationService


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


def _window_visible(cv2) -> bool:
    try:
        return cv2.getWindowProperty("Jutsunami", cv2.WND_PROP_VISIBLE) >= 1
    except cv2.error:
        return False


def run(camera: int = 0, log_path: Path = Path("logs/events.jsonl"),
        vfx_config: VfxConfig | None = None, legacy_effects: bool = False,
        profile: bool = False, width: int | None = None, height: int | None = None,
        fps: float | None = None, record: bool = False,
        record_path: Path | None = None) -> int:
    import cv2

    capture = open_camera(cv2, camera, width, height, fps)
    if not capture.isOpened():
        capture.release()
        print(f"Error: camera {camera} could not be opened. Check permissions or use --camera N.")
        return 2
    vfx_config = vfx_config or VfxConfig()
    engine = RecognitionEngine()
    manager = EffectManager(
        vfx_config,
        segmentation=SegmentationService(vfx_config) if vfx_config.segmentation else None,
    )
    perf = PerfStats() if profile else None
    enabled, landmarks_enabled, effects_enabled = True, True, True
    effect_started = -10.0
    effect_decision: Decision | None = None
    last_time = time.monotonic()
    fps = 0.0
    recorder = Recorder(cv2, record_path)
    if record:
        recorder.start()
    window_seen = False
    try:
        with HolisticTracker() as tracker:
            while True:
                if perf:
                    loop_start = time.perf_counter()
                ok, frame = capture.read()
                if not ok or frame is None:
                    print("Error: camera stopped returning frames.")
                    return 3
                frame_start = time.perf_counter()
                if perf:
                    perf.add("capture", frame_start - loop_start)
                frame = cv2.flip(frame, 1)
                now = time.monotonic()
                t0 = time.perf_counter()
                observation = tracker.process(frame, now)
                if perf:
                    perf.add("track", time.perf_counter() - t0)
                use_vfx = effects_enabled and not legacy_effects
                if use_vfx:
                    manager.observe_frame(frame, observation, now)  # clean frame, pre-overlay
                if perf:
                    recognition_start = time.perf_counter()
                decision = engine.process(observation, enabled)
                if perf:
                    perf.add("recognition", time.perf_counter() - recognition_start)
                delta = max(now - last_time, 1e-6)
                fps = 0.9 * fps + 0.1 * (1.0 / delta) if fps else 1.0 / delta
                last_time = now
                if decision.state == AppState.ACTIVATED:
                    effect_started = now
                    effect_decision = decision
                    _log_event(log_path, decision, now)
                t0 = time.perf_counter()
                if legacy_effects:
                    if landmarks_enabled:
                        draw_landmarks(frame, observation)
                    if effects_enabled:
                        draw_effect(frame, effect_decision or decision, now - effect_started)
                else:
                    if use_vfx:
                        manager.handle_decision(decision, now)
                        manager.render(frame, observation, now)
                    if landmarks_enabled:
                        draw_landmarks(frame, observation)
                if perf:
                    perf.add("draw_effects", time.perf_counter() - t0)
                status = "" if legacy_effects else f"  |  VFX {vfx_config.quality}"
                draw_hud(frame, decision, fps, enabled, status)
                recorder.write(frame, now)
                if recorder.active:  # on-screen marker only; added after the frame is recorded
                    cv2.circle(frame, (frame.shape[1] - 20, 20), 7, (0, 0, 255), -1)
                cv2.imshow("Jutsunami", frame)
                if perf:
                    perf.add("frame_total", time.perf_counter() - frame_start)
                key = cv2.waitKey(1) & 0xFF
                if perf:
                    perf.add("loop_total", time.perf_counter() - loop_start)
                if key in (ord("q"), 27):
                    return 0
                visible = _window_visible(cv2)
                if window_seen and not visible:  # closed with the window's X button
                    return 0
                window_seen = window_seen or visible
                if key == ord(" "):
                    enabled = not enabled
                elif key == ord("r"):
                    engine.reset()
                    manager.reset()
                elif key == ord("l"):
                    landmarks_enabled = not landmarks_enabled
                elif key == ord("e"):
                    effects_enabled = not effects_enabled
                    if not effects_enabled:
                        manager.reset()
                elif key == ord("c"):
                    recorder.toggle()
                elif key == ord("v") and not legacy_effects:
                    vfx_config = vfx_config.cycle_quality()
                    manager.set_config(vfx_config)
    except TrackerUnavailable as exc:
        print(f"Error: {exc}")
        return 4
    finally:
        recorder.stop()
        manager.close()
        capture.release()
        cv2.destroyAllWindows()
        if perf:
            print(perf.format())
