"""Rasengan / Chidori effects, live Shadow Clones, and jutsus repeated on clones (synthetic)."""

import numpy as np
import pytest
from vfx_helpers import activated, changed_pixels, charging, shift_observation

from jutsunami.domain import AppState, Observation
from jutsunami.engine import RecognitionEngine
from jutsunami.synthetic import fixture, make_hand, make_pose
from jutsunami.vfx import EffectManager, VfxConfig
from jutsunami.vfx.demo import combo_observation, run_combo
from jutsunami.vfx.fixtures import SceneMaskSegmenter, draw_person
from jutsunami.vfx.segmentation import InlineExecutor, SegmentationService

FINGERS = {"index", "middle", "ring", "pinky"}


def live_manager(config=None):
    cfg = config or VfxConfig()
    segmenter = SceneMaskSegmenter()
    service = SegmentationService(cfg, lambda: segmenter, InlineExecutor())
    return EffectManager(cfg, segmentation=service), segmenter


def step(manager, segmenter, obs, t, size=(320, 240)):
    frame, mask = draw_person(obs, *size)
    segmenter.mask = mask
    clean = frame.copy()
    manager.observe_frame(frame, obs, t)
    manager.render(frame, obs, t)
    return clean, frame


def rasengan_at(x, t, y=0.4):
    hand = make_hand((x, y), FINGERS, handedness="Left")
    pose = make_pose(wrists=((x, y + 0.07), (0.62, 0.8)), elbows=((0.3, 0.55), (0.62, 0.66)))
    return Observation(t, (hand,), pose)


def fist_at(x, t, y=0.4):
    hand = make_hand((x, y), handedness="Left")
    pose = make_pose(wrists=((x, y + 0.07), (0.62, 0.8)), elbows=((0.3, 0.55), (0.62, 0.66)))
    return Observation(t, (hand,), pose)


@pytest.mark.parametrize("size", [(160, 120), (640, 480), (1280, 720)])
@pytest.mark.parametrize("move", ["rasengan", "chidori"])
def test_hand_jutsu_renders_on_its_own_pose(move, size) -> None:
    for quality in ("full", "low"):
        manager, segmenter = live_manager(VfxConfig(quality=quality))
        manager.handle_decision(activated(move), 0.0)
        for i in range(16):
            clean, out = step(manager, segmenter, fixture(move, i / 30), i / 30, size)
        assert changed_pixels(out, clean) > 20, (move, size, quality)
        assert manager.stats.dropped_errors == 0, manager.stats.last_error


def test_rasengan_lasts_while_held_and_fades_when_the_hand_closes() -> None:
    manager, segmenter = live_manager()
    manager.handle_decision(activated("rasengan"), 0.0)
    t = 0.0
    while t < 6.0:
        step(manager, segmenter, rasengan_at(0.27, t), t)
        t += 1 / 30
    assert [e.move_id for e in manager.effects] == ["rasengan"]
    assert manager.effects[0].power == pytest.approx(1.0)
    while t < 7.2:
        step(manager, segmenter, fist_at(0.27, t), t)
        t += 1 / 30
    assert manager.effects == []


def test_fast_flick_throws_the_rasengan_and_it_leaves() -> None:
    manager, segmenter = live_manager()
    manager.handle_decision(activated("rasengan"), 0.0)
    t, x = 0.0, 0.27
    while t < 1.0:
        step(manager, segmenter, rasengan_at(x, t), t)
        t += 1 / 30
    effect = manager.effects[0]
    while effect.state != "thrown" and t < 1.4:
        x += 0.07  # ~2 frame widths per second
        step(manager, segmenter, rasengan_at(x, t), t)
        t += 1 / 30
    assert effect.state == "thrown" and effect.throw_dir[0] > 0.9
    while t < 3.6:
        step(manager, segmenter, fist_at(0.3, t), t)
        t += 1 / 30
    assert manager.effects == []


def test_slow_movement_and_chidori_are_never_thrown() -> None:
    for move, obs_at in (("rasengan", rasengan_at), ("chidori", None)):
        manager, segmenter = live_manager()
        manager.handle_decision(activated(move), 0.0)
        for i in range(60):
            t = i / 30
            obs = obs_at(0.2 + 0.003 * i, t) if obs_at else shift_observation(
                fixture("chidori", t), 0.02 * (i % 2))
            step(manager, segmenter, obs, t)
        assert manager.effects[0].state == "held", move


def test_live_clones_follow_the_user() -> None:
    def clone_region_after_move(live: bool) -> np.ndarray:
        manager, segmenter = live_manager(VfxConfig(clone_live=live, clone_opacity=1.0))
        obs = fixture("shadow_clone", 0.0)
        step(manager, segmenter, obs, 0.0, (640, 480))
        manager.handle_decision(activated("shadow_clone"), 0.0)
        out = None
        for i in range(1, 45):  # the user raises an arm after the clones appear
            t = i / 30
            obs = rasengan_at(0.27, t) if t > 0.9 else fixture("shadow_clone", t)
            _, out = step(manager, segmenter, obs, t, (640, 480))
        clone = next(e for e in manager.effects if e.move_id == "shadow_clone")
        assert len(clone.views) == 2
        assert (clone.live_frames_used > 0) == live
        x = clone.views[0].offset
        return out[150:480, 0:int(max(x[0], 0)) + 170]

    live, frozen = clone_region_after_move(True), clone_region_after_move(False)
    assert changed_pixels(live, frozen) > 500  # the live clone raised its arm too


def test_live_segmentation_only_runs_while_clones_are_up() -> None:
    manager, segmenter = live_manager(VfxConfig(clone_hold_s=1.0))
    for i in range(30):
        step(manager, segmenter, fixture("shadow_clone", i / 30), i / 30)
    assert segmenter.calls == 0
    manager.handle_decision(activated("shadow_clone"), 1.0)
    t = 1.0
    while manager.effects:
        step(manager, segmenter, fixture("shadow_clone", t), t)
        t += 1 / 30
    assert segmenter.calls > 20
    for _ in range(15):  # requests stop shortly after the clones are gone
        t += 1 / 30
        step(manager, segmenter, fixture("shadow_clone", t), t)
    settled = segmenter.calls
    for _ in range(30):
        t += 1 / 30
        step(manager, segmenter, fixture("shadow_clone", t), t)
    assert segmenter.calls == settled


def test_live_clone_falls_back_to_snapshot_when_segmentation_breaks() -> None:
    manager, segmenter = live_manager(VfxConfig(clone_opacity=1.0))
    obs = fixture("shadow_clone", 0.0)
    step(manager, segmenter, obs, 0.0, (640, 480))
    manager.handle_decision(activated("shadow_clone"), 0.0)
    for i in range(1, 20):
        step(manager, segmenter, obs, i / 30, (640, 480))
    segmenter.mask = None  # every later request fails
    for i in range(20, 60):
        clean, out = step(manager, segmenter, obs, i / 30, (640, 480))
        segmenter.mask = None
    clone = manager.effects[0]
    assert clone.state == "ready" and len(clone.views) == 2
    assert changed_pixels(out, clean) > 5000
    assert manager.stats.dropped_errors == 0


@pytest.mark.parametrize("move", ["rasengan", "chidori", "kamehameha"])
def test_jutsus_are_repeated_on_every_clone(move) -> None:
    def energy(with_clones: bool) -> int:
        manager, segmenter = live_manager(VfxConfig(clone_opacity=1.0))
        size = (640, 480)
        first = fixture("shadow_clone", 0.0)
        step(manager, segmenter, first, 0.0, size)
        if with_clones:
            manager.handle_decision(activated("shadow_clone"), 0.0)
        stage = "charge" if move == "kamehameha" else None
        for i in range(1, 50):
            t = i / 30
            obs = fixture(move, t, stage) if t > 0.6 else first
            if move == "kamehameha" and t > 0.6:
                manager.handle_decision(charging(), t)
            if i == 20 and move != "kamehameha":
                manager.handle_decision(activated(move), t)
            clean, out = step(manager, segmenter, obs, t, size)
        clone = next((e for e in manager.effects if e.move_id == "shadow_clone"), None)
        assert len(clone.views if clone else []) == (2 if with_clones else 0)
        # additive energy saturates blue; cloned skin/shirt pixels never get this bright
        glow = (out[:, :, 0] > 220) & (out[:, :, 0].astype(int) - clean[:, :, 0] > 40)
        return int(glow.sum())

    alone = energy(False)
    assert alone > 50
    assert energy(True) > 1.3 * alone + 30  # at least one clone copy is drawn in frame


def test_combo_sequence_fires_each_move_through_the_real_gate() -> None:
    engine = RecognitionEngine()
    fired = []
    for i in range(int(5.2 * 30)):
        decision = engine.process(combo_observation(i / 30))
        if decision.state == AppState.ACTIVATED:
            fired.append((decision.activated.id, round(i / 30, 2)))
    assert [m for m, _ in fired] == ["shadow_clone", "rasengan", "chidori"]
    assert fired[1][1] < 1.4  # chaining is not blocked by the previous move's cooldown


def test_combo_demo_renders_four_snapshots() -> None:
    shots = run_combo((320, 240))
    assert [label for label, _ in shots][0] == "clones appear" and len(shots) == 4
