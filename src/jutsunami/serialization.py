"""JSON-safe landmark capture format."""

from __future__ import annotations

from typing import Any

import numpy as np

from .domain import Hand, Observation


def observation_to_dict(observation: Observation, label: str | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {
        "timestamp_s": observation.timestamp_s,
        "frame_size": list(observation.frame_size),
        "hands": [
            {
                "handedness": hand.handedness,
                "score": hand.score,
                "landmarks": hand.landmarks.tolist(),
            }
            for hand in observation.hands
        ],
        "pose": observation.pose.tolist() if observation.pose is not None else None,
    }
    if label is not None:
        result["label"] = label
    return result


def observation_from_dict(data: dict[str, Any]) -> Observation:
    hands = tuple(
        Hand(
            np.asarray(item["landmarks"], dtype=float),
            item.get("handedness", "Unknown"),
            item.get("score", 1.0),
        )
        for item in data.get("hands", [])
    )
    pose_data = data.get("pose")
    pose = np.asarray(pose_data, dtype=float) if pose_data is not None else None
    frame_size = tuple(data.get("frame_size", (0, 0)))
    return Observation(float(data["timestamp_s"]), hands, pose, frame_size)

