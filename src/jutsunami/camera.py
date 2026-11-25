"""Camera opening with Windows backend fallback and optional capture settings."""

from __future__ import annotations

import sys
from typing import Any


def _backends(cv2: Any) -> list[int | None]:
    """Preferred OpenCV backends. On Windows the default MSMF backend is slow or fails on many
    webcams, so DirectShow is tried first; ``None`` means OpenCV's own default."""
    if sys.platform == "win32":
        return [getattr(cv2, "CAP_DSHOW", None), getattr(cv2, "CAP_MSMF", None), None]
    return [None]


def open_camera(cv2: Any, index: int, width: int | None = None, height: int | None = None,
                fps: float | None = None) -> Any:
    """Return an opened ``cv2.VideoCapture`` (or the last, unopened one if every backend fails)."""
    capture = None
    for backend in _backends(cv2):
        if capture is not None:
            capture.release()
        capture = cv2.VideoCapture(index) if backend is None else cv2.VideoCapture(index, backend)
        if capture.isOpened():
            break
    if capture is not None and capture.isOpened():
        for prop, value in (("CAP_PROP_FRAME_WIDTH", width), ("CAP_PROP_FRAME_HEIGHT", height),
                            ("CAP_PROP_FPS", fps)):
            if value and hasattr(capture, "set") and hasattr(cv2, prop):
                capture.set(getattr(cv2, prop), float(value))
    return capture
