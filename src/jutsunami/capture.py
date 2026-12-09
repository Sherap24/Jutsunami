"""Privacy-conscious labeled landmark capture: stores coordinates, not video."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from .presentation import draw_landmarks
from .serialization import observation_to_dict
from .tracking import HolisticTracker

LABELS = ("shadow_clone", "kamehameha", "unlimited_void", "gear_second", "rasengan",
          "chidori", "unknown")


def main() -> int:
    import cv2

    parser = argparse.ArgumentParser(description="Capture labeled landmark observations")
    parser.add_argument("label", choices=LABELS)
    parser.add_argument("--output", type=Path, default=Path("data/captures/landmarks.jsonl"))
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--every", type=int, default=3, help="Save every Nth frame while recording")
    args = parser.parse_args()
    capture = cv2.VideoCapture(args.camera)
    if not capture.isOpened():
        print(f"Error: camera {args.camera} could not be opened")
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    recording, frame_index, saved = False, 0, 0
    try:
        with HolisticTracker() as tracker, args.output.open("a", encoding="utf-8") as stream:
            while True:
                ok, frame = capture.read()
                if not ok:
                    return 3
                frame = cv2.flip(frame, 1)
                obs = tracker.process(frame, time.monotonic())
                draw_landmarks(frame, obs)
                if recording and frame_index % max(args.every, 1) == 0:
                    stream.write(json.dumps(observation_to_dict(obs, args.label)) + "\n")
                    stream.flush()
                    saved += 1
                frame_index += 1
                cv2.putText(frame, f"Label: {args.label} | saved: {saved} | SPACE record | Q quit",
                            (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                            (80, 80, 255) if recording else (220, 220, 220), 2, cv2.LINE_AA)
                cv2.imshow("Jutsunami Capture", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    return 0
                if key == ord(" "):
                    recording = not recording
    finally:
        capture.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    raise SystemExit(main())

