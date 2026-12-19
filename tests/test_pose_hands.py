from unittest.mock import Mock

import numpy as np
import pytest

from jutsunami.tracking import HolisticTracker, TrackerUnavailable


def test_optimized_tracker_processes_blank_frame(monkeypatch):
    mp = pytest.importorskip("mediapipe")
    fallback = Mock(side_effect=AssertionError("Unexpected Holistic fallback"))
    monkeypatch.setattr(mp.solutions.holistic, "Holistic", fallback)
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    with HolisticTracker() as tracker:
        result = tracker._model.process(frame)
        assert set(result._fields) == {
            "pose_landmarks", "left_hand_landmarks", "right_hand_landmarks",
        }
        observation = tracker.process(frame, timestamp_s=1.0)
    assert observation.timestamp_s == 1.0
    assert observation.hands == ()
    assert observation.pose is None
    assert observation.frame_size == (320, 240)
    fallback.assert_not_called()


@pytest.mark.parametrize("pose_hands", [True, False])
def test_tracker_can_use_full_holistic(monkeypatch, pose_hands):
    mp = pytest.importorskip("mediapipe")
    from jutsunami import pose_hands as pose_hands_module

    builder = Mock(side_effect=ValueError("Unsupported MediaPipe graph"))
    monkeypatch.setattr(pose_hands_module, "build_pose_hands", builder)
    model = Mock()
    fallback = Mock(return_value=model)
    monkeypatch.setattr(mp.solutions.holistic, "Holistic", fallback)
    with HolisticTracker(0.6, 0.7, pose_hands=pose_hands):
        fallback.assert_called_once_with(
            static_image_mode=False,
            model_complexity=1,
            smooth_landmarks=True,
            refine_face_landmarks=False,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.7,
        )
    if pose_hands:
        builder.assert_called_once_with(0.6, 0.7)
    else:
        builder.assert_not_called()
    model.close.assert_called_once_with()


def test_unavailable_graph_fails_cleanly(monkeypatch):
    mp = pytest.importorskip("mediapipe")
    from jutsunami import pose_hands

    monkeypatch.setattr(pose_hands, "build_pose_hands", Mock(side_effect=ValueError("bad graph")))
    monkeypatch.setattr(mp.solutions.holistic, "Holistic", Mock(side_effect=OSError("missing")))
    with pytest.raises(TrackerUnavailable, match="missing") as error:
        HolisticTracker()
    assert isinstance(error.value.__cause__, OSError)


def test_windows_cpu_settings_preserve_models(monkeypatch):
    pytest.importorskip("mediapipe")
    from mediapipe.calculators.tensor import inference_calculator_pb2

    from jutsunami import pose_hands

    constructor = Mock()
    monkeypatch.setattr(pose_hands, "SolutionBase", constructor)
    monkeypatch.setattr(pose_hands, "sys", Mock(platform="win32"))
    monkeypatch.setattr(pose_hands, "os", Mock(cpu_count=lambda: 16))
    pose_hands.build_pose_hands(0.6, 0.7)
    options = constructor.call_args.kwargs
    assert options["side_inputs"]["model_complexity"] == 1
    assert options["side_inputs"]["smooth_landmarks"]
    assert options["side_inputs"]["use_prev_landmarks"]
    assert sorted(options["calculator_params"].values()) == [0.6, 0.7]
    ext = inference_calculator_pb2.InferenceCalculatorOptions.ext
    graph = options["graph_config"]
    delegates = [node.options.Extensions[ext].delegate for node in graph.node
                 if node.options.HasExtension(ext)]
    assert len(delegates) == 6
    assert all(d.xnnpack.num_threads == 4 for d in delegates)
