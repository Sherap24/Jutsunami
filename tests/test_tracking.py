import numpy as np
import pytest

pytest.importorskip("mediapipe")

from jutsunami.tracking import HolisticTracker  # noqa: E402


def test_tracker_handles_blank_frame_without_landmarks() -> None:
    frame = np.zeros((120, 160, 3), dtype=np.uint8)
    with HolisticTracker() as tracker:
        observation = tracker.process(frame, timestamp_s=4.2)
    assert observation.timestamp_s == 4.2
    assert observation.frame_size == (160, 120)
    assert observation.hands == ()
    assert observation.pose is None
