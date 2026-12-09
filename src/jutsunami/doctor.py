"""Environment diagnostics: ``python -m jutsunami.doctor`` (or ``npm run doctor``)."""

from __future__ import annotations

import importlib
import os
import sys


def main() -> int:
    ok = True
    print(f"python  {sys.version.split()[0]} ({sys.executable})")
    if not ((3, 11) <= sys.version_info[:2] < (3, 13)):
        print("  WARN: Python 3.11 or 3.12 is required")
        ok = False
    if "onedrive" in os.getcwd().lower():
        print("  NOTE: project is inside OneDrive; if installs or file access misbehave, set "
              "JUTSUNAMI_VENV to a folder outside OneDrive (e.g. %LOCALAPPDATA%\\Jutsunami\\venv).")
    for name in ("numpy", "cv2", "mediapipe"):
        try:
            module = importlib.import_module(name)
            print(f"{name:9} ok {getattr(module, '__version__', '')}")
        except Exception as exc:  # noqa: BLE001 - diagnostic output
            print(f"{name:9} MISSING ({exc})")
            ok = False
    try:
        import mediapipe as mp

        for name in ("holistic", "selfie_segmentation"):
            getattr(mp.solutions, name)
        print("mediapipe solutions API ok")
    except Exception as exc:  # noqa: BLE001
        print(f"mediapipe solutions API MISSING ({exc}); install mediapipe==0.10.14")
        ok = False
    try:
        import cv2

        from .camera import open_camera

        for index in (0, 1):
            cap = open_camera(cv2, index)
            opened = cap.isOpened()
            cap.release()
            print(f"camera {index}: {'opens' if opened else 'cannot be opened'}")
    except Exception as exc:  # noqa: BLE001
        print(f"camera check skipped ({exc})")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
