"""Shared builders for VFX tests (synthetic scenes only)."""

import numpy as np

from jutsunami.domain import AppState, Decision, Evidence, Hand, Observation
from jutsunami.moves import MOVES
from jutsunami.synthetic import fixture
from jutsunami.vfx import EffectManager, VfxConfig
from jutsunami.vfx.fixtures import FixedMaskSegmenter, draw_person
from jutsunami.vfx.segmentation import InlineExecutor, SegmentationService

DT = 1 / 30


def activated(move: str, stage=None) -> Decision:
    return Decision(AppState.ACTIVATED, Evidence(move, 0.9, stage=stage), MOVES[move])


def charging() -> Decision:
    return Decision(AppState.RECOGNIZING, Evidence("kamehameha", 0.85, stage="charge"),
                    message="Charge detected; extend centrally")


def shift_observation(obs: Observation, dx: float, dy: float = 0.0) -> Observation:
    hands = tuple(Hand(h.landmarks + np.array([dx, dy, 0.0]), h.handedness) for h in obs.hands)
    pose = None
    if obs.pose is not None:
        pose = obs.pose.copy()
        pose[:, 0] += dx
        pose[:, 1] += dy
    return Observation(obs.timestamp_s, hands, pose, obs.frame_size)


def scene(label="shadow_clone", size=(320, 240), stage=None, t=0.0, dx=0.0):
    obs = fixture(label, t, stage)
    if dx:
        obs = shift_observation(obs, dx)
    frame, mask = draw_person(obs, size[0], size[1])
    return obs, frame, mask


def make_manager(config=None, size=(320, 240), mask=None, factory=None):
    cfg = config or VfxConfig()
    if mask is None:
        _, _, mask = scene(size=size)
    factory = factory or (lambda: FixedMaskSegmenter(mask))
    service = SegmentationService(cfg, factory, InlineExecutor())
    return EffectManager(cfg, segmentation=service)


def play(manager, obs, frame, t_start, seconds, dt=DT, observe=True):
    """Render frames of a static scene; returns the last rendered frame."""
    out = frame
    steps = int(round(seconds / dt))
    for i in range(steps + 1):
        t = t_start + i * dt
        out = frame.copy()
        if observe:
            manager.observe_frame(frame, obs, t)
        manager.render(out, obs, t)
    return out


def changed_pixels(a: np.ndarray, b: np.ndarray, tol: int = 6) -> int:
    return int((np.abs(a.astype(int) - b.astype(int)).max(axis=2) > tol).sum())
