"""Conservative, explainable per-frame gesture evidence."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .domain import Evidence, Observation
from .features import (
    elbow_extension,
    fist_score,
    hand_center,
    open_hand_score,
    palm_direction,
    point_score,
    torso_scale,
    two_finger_score,
    visibility,
)
from .geometry import distance, ramp_down, ramp_up, weighted_mean


@dataclass(frozen=True)
class RuleConfig:
    min_score: float = 0.72


class RuleRecognizer:
    """Produces evidence only; temporal triggering belongs to TemporalGate."""

    def __init__(self, config: RuleConfig | None = None) -> None:
        self.config = config or RuleConfig()

    def evaluate(self, observation: Observation) -> list[Evidence]:
        evidence = [
            self._shadow_clone(observation),
            self._unlimited_void(observation),
            self._gear_second(observation),
            self._kamehameha_stage(observation),
            self._rasengan(observation),
            self._chidori(observation),
        ]
        present = (item for item in evidence if item is not None)
        return sorted(present, key=lambda item: item.score, reverse=True)

    def _shadow_clone(self, obs: Observation) -> Evidence | None:
        if len(obs.hands) != 2:
            return None
        centers = [hand_center(hand) for hand in obs.hands]
        scale = torso_scale(obs)
        proximity = ramp_down(distance(centers[0], centers[1]) / scale, 0.15, 0.7)
        center = np.mean(centers, axis=0)
        centrality = ramp_down(abs(float(center[0]) - 0.5), 0.06, 0.24)
        chest_height = ramp_down(abs(float(center[1]) - 0.48), 0.08, 0.3)
        fingers = min(two_finger_score(hand) for hand in obs.hands)
        components = {"two_fingers": fingers, "hand_proximity": proximity,
                      "centrality": centrality, "chest_height": chest_height}
        score = weighted_mean([(fingers, 0.45), (proximity, 0.25), (centrality, 0.15),
                               (chest_height, 0.15)])
        return Evidence("shadow_clone", score, components)

    def _unlimited_void(self, obs: Observation) -> Evidence | None:
        if not obs.hands:
            return None
        best_hand = max(obs.hands, key=point_score)
        center = hand_center(best_hand)
        pointing = point_score(best_hand)
        high = ramp_down(float(center[1]), 0.18, 0.55)
        central = ramp_down(abs(float(center[0]) - 0.5), 0.05, 0.34)
        if obs.pose is not None and obs.pose[0, 3] > 0.5:
            near_face = ramp_down(distance(center, obs.pose[0]) / torso_scale(obs), 0.2, 1.1)
        else:
            near_face = weighted_mean([(high, 0.6), (central, 0.4)])
        components = {"index_pose": pointing, "high": high, "near_face": near_face}
        score = weighted_mean([(pointing, 0.55), (near_face, 0.3), (high, 0.15)])
        return Evidence("unlimited_void", score, components)

    def _gear_second(self, obs: Observation) -> Evidence | None:
        if len(obs.hands) != 2:
            return None
        centers = [hand_center(hand) for hand in obs.hands]
        fists = min(fist_score(hand) for hand in obs.hands)
        separation = ramp_up(distance(centers[0], centers[1]) / torso_scale(obs), 0.8, 1.8)
        low = float(np.mean([ramp_up(float(center[1]), 0.45, 0.72) for center in centers]))
        if obs.pose is not None and visibility(obs, (11, 12, 13, 14, 15, 16)) > 0.45:
            bent = 1.0 - 0.5 * (elbow_extension(obs, "left") + elbow_extension(obs, "right"))
        else:
            bent = 0.55
        components = {"fists": fists, "separation": separation, "low": low, "bent_arms": bent}
        score = weighted_mean([(fists, 0.45), (separation, 0.25), (low, 0.18), (bent, 0.12)])
        return Evidence("gear_second", score, components)

    def _kamehameha_stage(self, obs: Observation) -> Evidence | None:
        if len(obs.hands) != 2:
            return None
        centers = [hand_center(hand) for hand in obs.hands]
        center = np.mean(centers, axis=0)
        scale = torso_scale(obs)
        together = ramp_down(distance(centers[0], centers[1]) / scale, 0.12, 0.65)
        openish = float(np.mean([1.0 - fist_score(hand) for hand in obs.hands]))
        side = ramp_up(abs(float(center[0]) - 0.5), 0.12, 0.3)
        mid_height = ramp_down(abs(float(center[1]) - 0.58), 0.08, 0.3)
        charge = weighted_mean([(together, 0.4), (openish, 0.2), (side, 0.25), (mid_height, 0.15)])

        central = ramp_down(abs(float(center[0]) - 0.5), 0.05, 0.2)
        if obs.pose is not None and visibility(obs, (11, 12, 13, 14, 15, 16)) > 0.45:
            extended = 0.5 * (elbow_extension(obs, "left") + elbow_extension(obs, "right"))
        else:
            extended = ramp_down(float(center[1]), 0.32, 0.65)
        release = weighted_mean([(together, 0.35), (openish, 0.15), (central, 0.25),
                                 (extended, 0.25)])
        if charge >= release:
            return Evidence("kamehameha", charge, {"together": together, "side": side,
                                                    "open_hands": openish}, "charge")
        return Evidence("kamehameha", release, {"together": together, "central": central,
                                                 "arm_extension": extended}, "release")


    @staticmethod
    def _other_open_nearby(obs: Observation, hand) -> float:
        """How much a second open hand sits close to this one (Kamehameha-like): 0..1."""
        others = [other for other in obs.hands if other is not hand]
        if not others:
            return 0.0
        scale = torso_scale(obs)
        center = hand_center(hand)
        return max(
            min(open_hand_score(other),
                ramp_down(distance(hand_center(other), center) / scale, 0.35, 0.9))
            for other in others
        )

    def _rasengan(self, obs: Observation) -> Evidence | None:
        if not obs.hands:
            return None

        def score(hand) -> tuple[float, dict[str, float]]:
            center = hand_center(hand)
            opened = open_hand_score(hand)
            upright = ramp_up(-float(palm_direction(hand)[1]), 0.25, 0.8)
            height = ramp_down(abs(float(center[1]) - 0.42), 0.12, 0.3)
            if obs.pose is not None and obs.pose[0, 3] > 0.5:
                away = ramp_up(distance(center, obs.pose[0]) / torso_scale(obs), 0.45, 0.9)
            else:
                away = ramp_up(abs(float(center[0]) - 0.5), 0.05, 0.2)
            lone = 1.0 - self._other_open_nearby(obs, hand)
            value = weighted_mean([(opened, 0.45), (upright, 0.3), (height, 0.15), (away, 0.1)])
            return value * lone, {"open_hand": opened, "fingers_up": upright,
                                  "shoulder_height": height, "away_from_face": away,
                                  "single_open_hand": lone}

        value, components = max((score(hand) for hand in obs.hands), key=lambda item: item[0])
        return Evidence("rasengan", value, components)

    def _chidori(self, obs: Observation) -> Evidence | None:
        if not obs.hands:
            return None
        scale = torso_scale(obs)

        def score(hand) -> tuple[float, dict[str, float]]:
            center = hand_center(hand)
            opened = open_hand_score(hand)
            down = ramp_up(float(palm_direction(hand)[1]), 0.25, 0.8)
            low = ramp_up(float(center[1]), 0.45, 0.62)
            grip = 0.6
            for other in obs.hands:
                if other is not hand:
                    near_wrist = distance(hand_center(other), hand.landmarks[0]) / scale
                    grip = max(grip, ramp_down(near_wrist, 0.15, 0.5))
            lone = 1.0 - self._other_open_nearby(obs, hand)
            value = weighted_mean([(opened, 0.4), (down, 0.35), (low, 0.15), (grip, 0.1)])
            return value * lone, {"open_hand": opened, "fingers_down": down, "low": low,
                                  "wrist_grip": grip, "single_open_hand": lone}

        value, components = max((score(hand) for hand in obs.hands), key=lambda item: item[0])
        return Evidence("chidori", value, components)
