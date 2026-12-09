"""Per-frame effect context: landmark accessors (pixel space) and short landmark history."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from ..domain import Observation
from ..features import hand_center

NOSE, L_SHOULDER, R_SHOULDER = 0, 11, 12
L_ELBOW, R_ELBOW, L_WRIST, R_WRIST, L_HIP, R_HIP = 13, 14, 15, 16, 23, 24
MIN_VIS = 0.4


class LandmarkHistory:
    """Timestamped normalized wrist/hand positions (resolution independent) for motion trails."""

    def __init__(self, max_age_s: float = 1.5) -> None:
        self.max_age_s = max_age_s
        self._rows: deque[tuple[float, dict[str, tuple[float, float]]]] = deque()

    def push(self, now: float, observation: Observation | None) -> None:
        points: dict[str, tuple[float, float]] = {}
        if observation is not None:
            if observation.pose is not None:
                for name, idx in (("wrist_l", L_WRIST), ("wrist_r", R_WRIST)):
                    if observation.pose[idx, 3] >= MIN_VIS:
                        points[name] = (float(observation.pose[idx, 0]),
                                        float(observation.pose[idx, 1]))
            for hand in observation.hands:
                c = hand_center(hand)
                points[f"hand_{hand.handedness}"] = (float(c[0]), float(c[1]))
        self._rows.append((now, points))
        while self._rows and now - self._rows[0][0] > self.max_age_s:
            self._rows.popleft()

    def track(self, key: str, since: float) -> list[tuple[float, float, float]]:
        """(t, x_norm, y_norm) samples for key at or after `since`, oldest first."""
        return [(t, p[key][0], p[key][1]) for t, p in self._rows if t >= since and key in p]

    def keys(self) -> set[str]:
        return {k for _, p in self._rows for k in p}

    def clear(self) -> None:
        self._rows.clear()


@dataclass(frozen=True)
class CloneView:
    """Where one Shadow Clone is drawn: maps user pixel coordinates to clone pixel coordinates.

    ``observation`` holds the landmarks belonging to the image the clone was cut from (a live
    clone lags the camera slightly), so hand effects line up with the clone's own hands.
    """

    scale: float
    offset: tuple[float, float]
    opacity: float
    observation: Observation | None
    width: int
    height: int

    def map(self, point: tuple[float, float]) -> tuple[float, float]:
        return (point[0] * self.scale + self.offset[0], point[1] * self.scale + self.offset[1])

    def hands(self) -> list[tuple[str, tuple[float, float]]]:
        """(handedness, clone-space pixel centre) for the clone's own hands."""
        if self.observation is None:
            return []
        return [(h.handedness, self.map((float(c[0]) * self.width, float(c[1]) * self.height)))
                for h in self.observation.hands for c in (hand_center(h),)]


@dataclass
class EffectContext:
    width: int
    height: int
    now: float
    dt: float
    observation: Observation | None
    history: LandmarkHistory = field(default_factory=LandmarkHistory)
    clone_views: list[CloneView] = field(default_factory=list)

    @property
    def min_dim(self) -> int:
        return min(self.width, self.height)

    def px(self, x_norm: float, y_norm: float) -> tuple[float, float]:
        return x_norm * self.width, y_norm * self.height

    def hand_centers(self) -> list[tuple[float, float]]:
        if self.observation is None:
            return []
        return [self.px(*hand_center(h)) for h in self.observation.hands]

    def pose_point(self, index: int, min_vis: float = MIN_VIS) -> tuple[float, float] | None:
        pose = None if self.observation is None else self.observation.pose
        if pose is None or pose[index, 3] < min_vis:
            return None
        return self.px(float(pose[index, 0]), float(pose[index, 1]))

    def person_bbox(self) -> tuple[float, float, float, float] | None:
        """Approximate live person box from landmarks (head to hips/frame bottom, plus hands)."""
        obs = self.observation
        if obs is None:
            return None
        xs: list[float] = []
        ys: list[float] = []
        for idx in (NOSE, L_SHOULDER, R_SHOULDER, L_ELBOW, R_ELBOW, L_WRIST, R_WRIST,
                    L_HIP, R_HIP):
            p = self.pose_point(idx)
            if p:
                xs.append(p[0])
                ys.append(p[1])
        for hand in obs.hands:
            for pt in hand.landmarks:
                xs.append(float(pt[0]) * self.width)
                ys.append(float(pt[1]) * self.height)
        if not xs:
            return None
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        ls, rs = self.pose_point(L_SHOULDER), self.pose_point(R_SHOULDER)
        nose = self.pose_point(NOSE)
        if ls and rs:
            shoulder_w = abs(ls[0] - rs[0])
            if nose:
                y0 = min(y0, nose[1] - 0.8 * shoulder_w)
            hips = [p for p in (self.pose_point(L_HIP), self.pose_point(R_HIP)) if p]
            y1 = max(y1, max(p[1] for p in hips) + 0.2 * shoulder_w) if hips else float(self.height)
            x0, x1 = x0 - 0.15 * shoulder_w, x1 + 0.15 * shoulder_w
        else:
            pad = 0.08 * self.min_dim
            x0, x1, y0, y1 = x0 - pad, x1 + pad, y0 - pad, y1 + pad
        return (max(x0, 0.0), max(y0, 0.0), min(x1, float(self.width)), min(y1, float(self.height)))

    def body_center(self) -> tuple[float, float] | None:
        box = self.person_bbox()
        return None if box is None else ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
