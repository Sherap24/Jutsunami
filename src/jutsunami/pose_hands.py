"""Run only the pose and hand branches of MediaPipe 0.10.21's CPU Holistic graph."""

import os
import sys
from pathlib import Path

import mediapipe as mp
from google.protobuf.message import DecodeError
from mediapipe.framework import calculator_pb2
from mediapipe.python.solution_base import SolutionBase


def _configure_cpu(graph, threads: int):
    """Expand subgraphs in memory to configure the bundled XNNPACK delegates."""
    from mediapipe.calculators.tensor import inference_calculator_pb2
    from mediapipe.python._framework_bindings import validated_graph_config

    validated = validated_graph_config.ValidatedGraphConfig()
    validated.initialize(graph_config=graph)
    expanded = calculator_pb2.CalculatorGraphConfig.FromString(validated.binary_config)
    extension = inference_calculator_pb2.InferenceCalculatorOptions.ext
    for node in expanded.node:
        if node.options.HasExtension(extension):
            delegate = node.options.Extensions[extension].delegate
            if delegate.HasField("xnnpack"):
                delegate.xnnpack.num_threads = threads
    return expanded


def build_pose_hands(detection_confidence: float, tracking_confidence: float) -> SolutionBase:
    """Keep the stock models and thresholds. Never edit the installed graph on disk."""
    path = Path(mp.__file__).parent / "modules/holistic_landmark/holistic_landmark_cpu.binarypb"
    try:
        graph = calculator_pb2.CalculatorGraphConfig.FromString(path.read_bytes())
    except DecodeError as exc:
        raise ValueError("Invalid MediaPipe Holistic graph") from exc
    if [node.calculator for node in graph.node] != [
        "PoseLandmarkCpu",
        "HandLandmarksLeftAndRightCpu",
        "SplitNormalizedLandmarkListCalculator",
        "FaceLandmarksFromPoseCpu",
    ]:
        raise ValueError("Unexpected MediaPipe Holistic graph structure")

    # Only the face mesh consumes this split of the pose landmarks.
    del graph.node[2:]
    graph.output_stream.remove("FACE_LANDMARKS:face_landmarks")
    graph.input_side_packet.remove("REFINE_FACE_LANDMARKS:refine_face_landmarks")
    # Windows wheels leave XNNPACK at its default. Bound per-model parallelism
    # so concurrent hand models and the segmentation worker have CPU headroom.
    if sys.platform == "win32" and (os.cpu_count() or 1) >= 8:
        graph = _configure_cpu(graph, 4)
    return SolutionBase(
        graph_config=graph,
        side_inputs={
            "model_complexity": 1,
            "smooth_landmarks": True,
            "enable_segmentation": False,
            "smooth_segmentation": True,
            "use_prev_landmarks": True,
        },
        calculator_params={
            "poselandmarkcpu__posedetectioncpu__TensorsToDetectionsCalculator.min_score_thresh":
                detection_confidence,
            "poselandmarkcpu__poselandmarkbyroicpu__"
            "tensorstoposelandmarksandsegmentation__ThresholdingCalculator.threshold":
                tracking_confidence,
        },
        outputs=["pose_landmarks", "left_hand_landmarks", "right_hand_landmarks"],
    )
