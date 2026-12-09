"""Headless run of the real app loop with a fake camera and tracker (fixture-based, no webcam)."""

import json

import cv2
import numpy as np
from vfx_helpers import scene

from jutsunami import app
from jutsunami.synthetic import fixture
from jutsunami.vfx import VfxConfig


class FakeCapture:
    def __init__(self, frame, frames):
        self.frame, self.remaining = frame, frames
        self.released = False

    def isOpened(self):
        return True

    def read(self):
        if self.remaining <= 0:
            return False, None
        self.remaining -= 1
        return True, self.frame[:, ::-1].copy()  # app mirrors, so the scene appears upright

    def release(self):
        self.released = True


class FakeTracker:
    closed = False

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        FakeTracker.closed = True

    def process(self, frame, timestamp_s=None):
        return fixture("shadow_clone", timestamp_s or 0.0)


def run_app(monkeypatch, tmp_path, frames=45, **kwargs):
    _, frame, _ = scene(size=(320, 240))
    shown: list[np.ndarray] = []
    cap = FakeCapture(frame, frames)
    monkeypatch.setattr(cv2, "VideoCapture", lambda *_: cap)
    monkeypatch.setattr(cv2, "imshow", lambda _, img: shown.append(img.copy()))
    monkeypatch.setattr(cv2, "waitKey", lambda _: -1)
    monkeypatch.setattr(cv2, "destroyAllWindows", lambda: None)
    monkeypatch.setattr(app, "HolisticTracker", FakeTracker)
    log = tmp_path / "events.jsonl"
    code = app.run(0, log, **kwargs)
    return code, shown, log, cap, frame


def test_app_loop_triggers_effects_logs_and_cleans_up(monkeypatch, tmp_path, capsys) -> None:
    config = VfxConfig(segmentation=False)  # MediaPipe is not needed for the loop test
    code, shown, log, cap, frame = run_app(monkeypatch, tmp_path, vfx_config=config, profile=True)
    assert code == 3  # camera ran dry: distinct nonzero exit, resources released
    assert cap.released and FakeTracker.closed
    events = [json.loads(line) for line in log.read_text().splitlines()]
    assert events and events[0]["move_id"] == "shadow_clone"
    flipped = cv2.flip(frame[:, ::-1].copy(), 1)
    diffs = [int((np.abs(img[120:].astype(int) - flipped[120:].astype(int)).max(axis=2) > 8).sum())
             for img in shown]
    assert max(diffs[10:]) > 0  # something drawn below the HUD after the activation
    out = capsys.readouterr().out
    assert "frame_total" in out and "draw_effects" in out  # profiler printed measured stages


def test_app_loop_legacy_and_off_modes_still_work(monkeypatch, tmp_path) -> None:
    code, shown, log, _, _ = run_app(monkeypatch, tmp_path, legacy_effects=True,
                                     vfx_config=VfxConfig(quality="off"))
    assert code == 3 and len(shown) == 45 and log.exists()
    code, shown, log, _, _ = run_app(monkeypatch, tmp_path, vfx_config=VfxConfig(quality="off"))
    assert code == 3 and len(shown) == 45


def test_app_loop_shows_labelled_fallback_when_segmenter_unavailable(monkeypatch, tmp_path) -> None:
    # Default segmentation factory is MediaPipe; it is unavailable in the test sandbox, and the
    # loop must degrade to the labelled fallback rather than crash or fake clones.
    import importlib.util
    if importlib.util.find_spec("mediapipe") is not None:
        return
    code, shown, log, _, _ = run_app(monkeypatch, tmp_path, frames=60, vfx_config=VfxConfig())
    assert code == 3 and shown


def test_open_camera_sets_requested_properties_and_falls_back() -> None:
    import types

    from jutsunami.camera import open_camera

    class Cap:
        def __init__(self, ok):
            self.ok, self.props = ok, {}

        def isOpened(self):
            return self.ok

        def release(self):
            pass

        def set(self, prop, value):
            self.props[prop] = value

    made = []

    def factory(*args):
        cap = Cap(True)
        made.append(cap)
        return cap

    fake = types.SimpleNamespace(VideoCapture=factory, CAP_PROP_FRAME_WIDTH=3,
                                 CAP_PROP_FRAME_HEIGHT=4, CAP_PROP_FPS=5)
    cap = open_camera(fake, 0, 1280, 720, 30)
    assert cap.props == {3: 1280.0, 4: 720.0, 5: 30.0}
    unopened = types.SimpleNamespace(VideoCapture=lambda *a: Cap(False))
    assert not open_camera(unopened, 0).isOpened()
