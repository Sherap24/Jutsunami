"""Shared immutable domain objects."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np
from numpy.typing import NDArray

Points = NDArray[np.float64]


class AppState(str, Enum):  # noqa: UP042 - keep str() behaviour
    READY = "ready"
    RECOGNIZING = "recognizing"
    ACTIVATED = "activated"
    COOLDOWN = "cooldown"
    PAUSED = "paused"


@dataclass(frozen=True)
class Hand:
    """One MediaPipe-compatible hand: 21 normalized xyz landmarks."""

    landmarks: Points
    handedness: str = "Unknown"
    score: float = 1.0

    def __post_init__(self) -> None:
        array = np.asarray(self.landmarks, dtype=np.float64)
        if array.shape != (21, 3):
            raise ValueError(f"hand landmarks must have shape (21, 3), got {array.shape}")
        object.__setattr__(self, "landmarks", array)


@dataclass(frozen=True)
class Observation:
    """Per-frame landmark observation; pose uses MediaPipe's 33 xyzw convention."""

    timestamp_s: float
    hands: tuple[Hand, ...] = ()
    pose: Points | None = None
    frame_size: tuple[int, int] = (0, 0)

    def __post_init__(self) -> None:
        if self.pose is not None:
            array = np.asarray(self.pose, dtype=np.float64)
            if array.shape != (33, 4):
                raise ValueError(f"pose landmarks must have shape (33, 4), got {array.shape}")
            object.__setattr__(self, "pose", array)


@dataclass(frozen=True)
class Evidence:
    move_id: str
    score: float
    components: dict[str, float] = field(default_factory=dict)
    stage: str | None = None


@dataclass(frozen=True)
class Move:
    id: str
    name: str
    franchise: str
    color_bgr: tuple[int, int, int]
    description: str


@dataclass(frozen=True)
class Decision:
    state: AppState
    candidate: Evidence | None = None
    activated: Move | None = None
    message: str = ""

