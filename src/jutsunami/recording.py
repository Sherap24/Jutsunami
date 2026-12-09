"""Opt-in video recording of the displayed frames.

Recordings contain the camera image, so recording is off by default and the default folder
(``recordings/``) is git-ignored.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

OUTPUT_FPS = 30.0


def default_recording_path() -> Path:
    return Path("recordings") / f"jutsunami-{time.strftime('%Y%m%d-%H%M%S')}.mp4"


def _unused(path: Path) -> Path:
    """Never overwrite an earlier take: add -2, -3, ... when the file already exists."""
    candidate, number = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem}-{number}{path.suffix}")
        number += 1
    return candidate


class Recorder:
    """Writes a constant-rate video whose duration matches wall-clock time.

    The app's frame rate varies (tracking and effects cost different amounts), so each frame is
    repeated or skipped according to its timestamp instead of trusting the camera's nominal rate.
    """

    def __init__(self, cv2: Any, path: Path | None = None) -> None:
        self._cv2 = cv2
        self._path = path
        self._writer: Any = None
        self._started: float | None = None
        self._written = 0
        self._size = (0, 0)
        self.active = False
        self.path: Path | None = None
        self.codec = ""

    def start(self) -> None:
        self.active, self._started, self._written = True, None, 0

    def toggle(self) -> None:
        if self.active:
            self.stop()
        else:
            self.start()

    def _open(self, size: tuple[int, int]) -> bool:
        cv2 = self._cv2
        target = _unused(Path(self._path) if self._path else default_recording_path())
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            print(f"Error: cannot create recording folder {target.parent}: {exc}")
            return False
        # H.264 plays in browsers (and on GitHub); mp4v is the widely available fallback.
        attempts: list[tuple[str, int | None]] = [("avc1", None), ("mp4v", None)]
        if sys.platform == "win32" and hasattr(cv2, "CAP_MSMF"):
            attempts.insert(0, ("H264", cv2.CAP_MSMF))
        for codec, backend in attempts:
            fourcc = cv2.VideoWriter_fourcc(*codec)
            args = (str(target), fourcc, OUTPUT_FPS, size)
            if backend is not None:
                args = (str(target), backend, fourcc, OUTPUT_FPS, size)
            writer = cv2.VideoWriter(*args)
            if writer.isOpened():
                self._writer, self._size = writer, size
                self.path, self.codec = target, codec
                print(f"Recording to {target} ({codec})")
                return True
            writer.release()
        print(f"Error: could not open a video writer for {target}; recording is off.")
        return False

    def write(self, frame: np.ndarray, timestamp_s: float) -> None:
        if not self.active:
            return
        size = (frame.shape[1], frame.shape[0])
        if self._writer is None and not self._open(size):
            self.active = False
            return
        if self._started is None:
            self._started = timestamp_s
        due = int((timestamp_s - self._started) * OUTPUT_FPS + 1e-6) + 1
        if due <= self._written:
            return
        if size != self._size:
            frame = self._cv2.resize(frame, self._size)
        while self._written < due:
            self._writer.write(frame)
            self._written += 1

    def stop(self) -> None:
        self.active = False
        writer, self._writer = self._writer, None
        if writer is None:
            return
        writer.release()
        print(f"Saved {self.path} ({self._written / OUTPUT_FPS:.1f} s)")
