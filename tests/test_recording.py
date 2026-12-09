"""Recorder behaviour with a fake OpenCV, plus app-loop wiring (no webcam, no real codec)."""

import types

import cv2
import numpy as np
from test_vfx_app import run_app

from jutsunami import cli
from jutsunami.recording import OUTPUT_FPS, Recorder
from jutsunami.vfx import VfxConfig


class FakeWriter:
    def __init__(self, opens=True):
        self.opens, self.frames, self.released = opens, [], False

    def isOpened(self):
        return self.opens

    def write(self, frame):
        self.frames.append(frame.shape)

    def release(self):
        self.released = True


def fake_cv2(writers, opens=True):
    def make(*args):
        writers.append(FakeWriter(opens))
        return writers[-1]

    return types.SimpleNamespace(VideoWriter=make, VideoWriter_fourcc=lambda *c: 0)


FRAME = np.zeros((48, 64, 3), np.uint8)


def test_video_duration_follows_wall_clock_not_frame_count(tmp_path) -> None:
    for app_fps in (12.0, 60.0):
        writers: list[FakeWriter] = []
        recorder = Recorder(fake_cv2(writers), tmp_path / "deep" / "take.mp4")
        recorder.start()
        for index in range(int(app_fps * 2)):
            recorder.write(FRAME, 100.0 + index / app_fps)
        recorder.stop()
        assert abs(len(writers[-1].frames) / OUTPUT_FPS - 2.0) < 0.1
        assert writers[-1].released
    assert (tmp_path / "deep").is_dir()


def test_inactive_recorder_writes_nothing(tmp_path) -> None:
    writers: list[FakeWriter] = []
    recorder = Recorder(fake_cv2(writers), tmp_path / "take.mp4")
    recorder.write(FRAME, 0.0)
    recorder.stop()
    assert not writers


def test_writer_failure_is_reported_and_disables_recording(tmp_path, capsys) -> None:
    writers: list[FakeWriter] = []
    recorder = Recorder(fake_cv2(writers, opens=False), tmp_path / "take.mp4")
    recorder.start()
    recorder.write(FRAME, 0.0)
    assert not recorder.active and all(w.released for w in writers)
    assert "could not open" in capsys.readouterr().out


def test_second_take_does_not_overwrite_the_first(tmp_path) -> None:
    (tmp_path / "take.mp4").write_bytes(b"first")
    recorder = Recorder(fake_cv2([]), tmp_path / "take.mp4")
    recorder.toggle()
    recorder.write(FRAME, 0.0)
    recorder.toggle()
    assert recorder.path == tmp_path / "take-2.mp4"


def test_app_records_shown_frames_and_releases_writer(monkeypatch, tmp_path) -> None:
    writers: list[FakeWriter] = []
    monkeypatch.setattr(cv2, "VideoWriter", fake_cv2(writers).VideoWriter)
    code, *_ = run_app(monkeypatch, tmp_path, vfx_config=VfxConfig(quality="off"),
                       record=True, record_path=tmp_path / "take.mp4")
    assert code == 3 and writers[-1].frames and writers[-1].released


def test_app_quits_when_window_is_closed(monkeypatch, tmp_path) -> None:
    states = iter([1.0, 1.0, 0.0])
    monkeypatch.setattr(cv2, "getWindowProperty", lambda *_: next(states))
    code, shown, *_ = run_app(monkeypatch, tmp_path, vfx_config=VfxConfig(quality="off"))
    assert code == 0 and len(shown) == 3


def test_cli_record_flag(monkeypatch) -> None:
    seen = []
    monkeypatch.setattr(cli, "run", lambda *a, **k: seen.append(k) or 0)
    for argv in ([], ["--record"], ["--record", "x.mp4"]):
        monkeypatch.setattr("sys.argv", ["jutsunami", *argv])
        cli.main()
    assert [(k["record"], str(k["record_path"])) for k in seen] == [
        (False, "None"), (True, "None"), (True, "x.mp4")]
