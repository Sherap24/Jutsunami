from concurrent.futures import Future

import numpy as np
import pytest
from vfx_helpers import DT, activated, changed_pixels, charging, make_manager, play, scene

from jutsunami.vfx import VfxConfig
from jutsunami.vfx.context import EffectContext
from jutsunami.vfx.effects.kamehameha import KamehamehaEffect, ray_to_frame_edge
from jutsunami.vfx.fixtures import EYE
from jutsunami.vfx.segmentation import CutoutFailure

SIZES = [(160, 120), (320, 240), (640, 480), (1280, 720)]
MOVES = ("shadow_clone", "kamehameha", "unlimited_void", "gear_second")


def eye_mask(frame) -> np.ndarray:
    b, g, r = (frame[:, :, i].astype(int) for i in range(3))
    return (abs(b - EYE[0]) < 40) & (abs(g - EYE[1]) < 40) & (abs(r - EYE[2]) < 40)


def run_to(manager, move, size, at, stage=None):
    obs, frame, _ = scene("kamehameha" if move == "kamehameha" else "shadow_clone", size=size,
                          stage=stage)
    manager.observe_frame(frame, obs, 0.0)
    if move == "kamehameha":
        manager.handle_decision(charging(), 0.0)
    manager.handle_decision(activated(move, "release" if move == "kamehameha" else None), 0.05)
    return obs, frame, play(manager, obs, frame, 0.05, at, observe=False)


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("move", MOVES)
def test_every_effect_renders_at_every_resolution(move, size) -> None:
    for quality in ("full", "low"):
        manager = make_manager(VfxConfig(quality=quality), size=size)
        stage = "charge" if move == "kamehameha" else None
        obs, frame, out = run_to(manager, move, size, 0.5, stage)
        assert out.shape == frame.shape and out.dtype == np.uint8
        assert changed_pixels(out, frame) > 20, (move, size, quality)
        assert manager.stats.dropped_errors == 0, manager.stats.last_error


def test_clone_is_made_of_real_captured_pixels() -> None:
    cfg = VfxConfig(clone_opacity=1.0)
    manager = make_manager(cfg, size=(640, 480))
    obs, frame, out = run_to(manager, "shadow_clone", (640, 480), 2.0)
    assert changed_pixels(out, frame) > 5000
    # the user's distinctive face colour appears in extra places: two clones' eyes (4 blobs more)
    h, w = frame.shape[:2]
    base_cols = np.where(eye_mask(frame).any(axis=0))[0]
    out_cols = np.where(eye_mask(out).any(axis=0))[0]
    original_span = (base_cols.min(), base_cols.max())
    outside = [c for c in out_cols if c < original_span[0] - 5 or c > original_span[1] + 5]
    assert any(c < original_span[0] for c in outside) and any(c > original_span[1] for c in outside)
    assert eye_mask(out).sum() > 1.3 * eye_mask(frame).sum()  # original + two (smaller) clone faces


def test_clones_do_not_cover_the_original_user() -> None:
    manager = make_manager(VfxConfig(clone_opacity=1.0), size=(640, 480))
    obs, frame, out = run_to(manager, "shadow_clone", (640, 480), 2.0)
    ctx = EffectContext(640, 480, 0.0, 0.0, obs)
    x0, y0, x1, y1 = ctx.person_bbox()
    pad = 0.03 * 480
    region = (slice(int(y0 + pad), int(y1 - pad)), slice(int(x0 + pad), int(x1 - pad)))
    assert np.array_equal(out[region], frame[region])


def test_clones_stay_inside_frame_for_off_center_user() -> None:
    for dx in (-0.25, 0.0, 0.25):
        obs, frame, mask = scene(size=(640, 480), dx=dx)
        manager = make_manager(size=(640, 480), mask=mask)
        manager.observe_frame(frame, obs, 0.0)
        manager.handle_decision(activated("shadow_clone"), 0.05)
        out = play(manager, obs, frame, 0.05, 2.0, observe=False)
        assert out.shape == frame.shape and manager.stats.dropped_errors == 0
        effect = manager.effects[0]
        assert effect.state == "ready"
        for placement in effect._plan.placements:
            assert placement.x >= 0 and placement.x + placement.width <= 640
            assert placement.y >= 0 and placement.y + placement.height <= 480


def test_clone_timeline_fades_in_holds_and_out() -> None:
    cfg = VfxConfig(clone_hold_s=1.0, clone_fade_in_s=0.5, clone_fade_out_s=0.5,
                    fallback_banner_s=0.5)
    manager = make_manager(cfg)
    obs, frame, _ = scene()
    manager.observe_frame(frame, obs, 0.0)
    manager.handle_decision(activated("shadow_clone"), 0.0)
    amounts = []
    for t in (0.05, 0.25, 0.8, 1.2, 1.9, 4.0):
        out = frame.copy()
        manager.render(out, obs, t)
        amounts.append(changed_pixels(out, frame))
    assert amounts[0] < amounts[2] and amounts[2] > amounts[4]
    assert manager.effects == [] and amounts[-1] == 0  # configurable total duration respected


def test_hold_duration_is_configurable() -> None:
    def finish_time(hold):
        manager = make_manager(VfxConfig(clone_hold_s=hold))
        obs, frame, _ = scene()
        manager.observe_frame(frame, obs, 0.0)
        manager.handle_decision(activated("shadow_clone"), 0.0)
        t = 0.0
        while t < 30:
            manager.render(frame.copy(), obs, t)
            if not manager.effects:
                return t
            t += 0.1
        return t

    assert finish_time(6.0) - finish_time(1.0) > 4.5


def test_segmentation_failure_shows_labelled_fallback_not_clones() -> None:
    def failing():
        class Seg:
            def segment(self, f):
                return np.zeros(f.shape[:2], np.float32)  # nobody found

            def close(self):
                pass
        return Seg()

    manager = make_manager(factory=failing)
    obs, frame, _ = scene()
    manager.observe_frame(frame, obs, 0.0)
    manager.handle_decision(activated("shadow_clone"), 0.05)
    out = frame.copy()
    manager.render(out, obs, 0.1)
    effect = manager.effects[0]
    assert effect.state == "failed" and "FALLBACK" in effect.label
    assert "no person" in effect.failure and manager.labels() == [effect.label]
    assert changed_pixels(out, frame) > 0  # banner drawn, never silent
    manager.render(frame.copy(), obs, 3.0)
    assert manager.effects == []


def test_missing_capture_frame_is_a_labelled_failure() -> None:
    manager = make_manager()
    obs, frame, _ = scene()
    manager.handle_decision(activated("shadow_clone"), 0.0)  # nothing buffered yet
    manager.render(frame.copy(), obs, 0.1)
    effect = manager.effects[0]
    assert effect.state == "failed" and "no captured frame" in effect.failure


def test_segmentation_timeout_falls_back() -> None:
    class NeverDone:
        def submit(self, frame):
            return Future()

        def close(self):
            pass

    from jutsunami.vfx import EffectManager
    manager = EffectManager(VfxConfig(segmentation_timeout_s=1.0), segmentation=NeverDone())
    obs, frame, _ = scene()
    manager.observe_frame(frame, obs, 0.0)
    manager.handle_decision(activated("shadow_clone"), 0.0)
    manager.render(frame.copy(), obs, 0.5)
    assert manager.effects[0].state == "pending"
    manager.render(frame.copy(), obs, 1.5)
    assert manager.effects[0].state == "failed" and "timed out" in manager.effects[0].failure


def test_segmentation_disabled_in_config_uses_fallback() -> None:
    manager = make_manager(VfxConfig(segmentation=False))
    obs, frame, _ = scene()
    manager.observe_frame(frame, obs, 0.0)
    manager.handle_decision(activated("shadow_clone"), 0.0)
    manager.render(frame.copy(), obs, 0.1)
    assert "disabled" in manager.effects[0].failure


def centroid(diff_mask: np.ndarray):
    ys, xs = np.nonzero(diff_mask)
    return xs.mean(), ys.mean()


def diff_mask(a, b, tol=12):
    return np.abs(a.astype(int) - b.astype(int)).max(axis=2) > tol


def test_kamehameha_charge_follows_tracked_hands() -> None:
    size = (640, 480)
    centroids = []
    for dx in (0.0, 0.12):
        obs, frame, _ = scene("kamehameha", size=size, stage="charge", dx=dx)
        manager = make_manager(size=size)
        manager.handle_decision(charging(), 0.0)
        out = frame.copy()
        manager.render(out, obs, 0.0)
        out = frame.copy()
        manager.handle_decision(charging(), 0.5)
        manager.render(out, obs, 0.5)
        palms = [h.landmarks[[0, 5, 9, 13, 17], :2].mean(axis=0) for h in obs.hands]
        hands = np.mean(palms, axis=0)
        cx, cy = centroid(diff_mask(out, frame))
        assert abs(cx - hands[0] * 640) < 0.08 * 640 and abs(cy - hands[1] * 480) < 0.08 * 480
        centroids.append(cx)
    assert abs((centroids[1] - centroids[0]) - 0.12 * 640) < 0.04 * 640


def test_kamehameha_direction_rules() -> None:
    cfg = VfxConfig()
    obs, frame, _ = scene("kamehameha", stage="release")
    ctx = EffectContext(640, 480, 1.0, DT, obs)
    moving = KamehamehaEffect(cfg, 0.0)
    moving.trail.extend([(0.0, 0.8, 0.5), (0.5, 0.7, 0.5)])
    d, src = moving._choose_direction(ctx, (320.0, 240.0))
    assert src == "hand_motion" and d[0] < -0.9  # continues the rightwards-to-centre motion
    long_arms, _, _ = scene("kamehameha", stage="charge")
    ctx_arms = EffectContext(640, 480, 1.0, DT, long_arms)
    d, src = KamehamehaEffect(cfg, 0.0)._choose_direction(ctx_arms, (320.0, 240.0))
    assert src == "forearm" and abs(np.hypot(*d) - 1.0) < 1e-6
    # release pose points at the camera: forearms are too short to give a direction
    d, src = KamehamehaEffect(cfg, 0.0)._choose_direction(ctx, (320.0, 240.0))
    assert src == "horizontal_default"
    blind = EffectContext(640, 480, 1.0, DT, None)
    d, src = KamehamehaEffect(cfg, 0.0)._choose_direction(blind, (100.0, 240.0))
    assert src == "horizontal_default" and d == (1.0, 0.0)
    d, _ = KamehamehaEffect(cfg, 0.0)._choose_direction(blind, (500.0, 240.0))
    assert d == (-1.0, 0.0)


def test_ray_to_frame_edge() -> None:
    assert ray_to_frame_edge((100.0, 50.0), (1.0, 0.0), 300, 200) == 200.0
    assert ray_to_frame_edge((100.0, 50.0), (-1.0, 0.0), 300, 200) == 100.0
    assert abs(ray_to_frame_edge((0.0, 0.0), (0.6, 0.8), 300, 200) - 250.0) < 1e-6
    assert ray_to_frame_edge((10.0, 10.0), (0.0, 0.0), 300, 200) == 1.0


def test_gear_second_effect_is_anchored_to_the_body() -> None:
    size = (640, 480)
    centers = []
    for dx in (-0.2, 0.2):
        obs, frame, _ = scene(size=size, dx=dx)
        manager = make_manager(size=size)
        manager.observe_frame(frame, obs, 0.0)
        manager.handle_decision(activated("gear_second"), 0.0)
        out = play(manager, obs, frame, 0.0, 0.6, observe=False)
        ctx = EffectContext(640, 480, 0.0, 0.0, obs)
        x0, y0, x1, y1 = ctx.person_bbox()
        cx, _ = centroid(diff_mask(out, frame, 10))
        assert x0 - 0.1 * 640 <= cx <= x1 + 0.1 * 640  # aura/steam centred on the live user
        centers.append(cx)
    assert centers[1] - centers[0] > 0.25 * 640


def test_gear_second_trails_follow_wrist_motion() -> None:
    from jutsunami.domain import Observation
    from jutsunami.synthetic import make_hand, make_pose
    manager = make_manager()
    manager.handle_decision(activated("gear_second"), 0.0)
    _, frame, _ = scene()
    out = frame
    for i in range(10):  # sweep right wrist upward
        y = 0.7 - 0.03 * i
        obs = Observation(i * DT, (make_hand((0.3, 0.7)), make_hand((0.7, y))),
                          make_pose(wrists=((0.3, 0.7), (0.7, y))))
        manager.observe_frame(frame, obs, i * DT)
        out = frame.copy()
        manager.render(out, obs, i * DT)
    assert len(manager.history.track("wrist_r", 0.0)) == 10
    assert changed_pixels(out, frame) > 100


def test_unlimited_void_keeps_user_visible_and_darkens_surroundings() -> None:
    size = (640, 480)
    manager = make_manager(size=size)
    obs, frame, out = run_to(manager, "unlimited_void", size, 1.5)
    ctx = EffectContext(640, 480, 0.0, 0.0, obs)
    x0, y0, x1, y1 = ctx.person_bbox()
    cx, cy = int((x0 + x1) / 2), int((y0 + y1) / 2)
    user = (slice(cy - 20, cy + 20), slice(cx - 15, cx + 15))
    corner = (slice(5, 60), slice(5, 60))
    user_ratio = out[user].mean() / max(frame[user].mean(), 1)
    corner_ratio = out[corner].mean() / max(frame[corner].mean(), 1)
    assert user_ratio > 0.75 and corner_ratio < 0.7 and user_ratio > corner_ratio + 0.15


def test_unlimited_void_without_landmarks_is_conservative_and_safe() -> None:
    manager = make_manager()
    _, frame, _ = scene()
    manager.handle_decision(activated("unlimited_void"), 0.0)
    out = play(manager, None, frame, 0.0, 1.5, observe=False)
    assert changed_pixels(out, frame) > 100 and manager.stats.dropped_errors == 0


@pytest.mark.parametrize("move", MOVES)
def test_rendering_is_deterministic(move) -> None:
    outs = []
    for _ in range(2):
        manager = make_manager(size=(320, 240))
        stage = "charge" if move == "kamehameha" else None
        _, _, out = run_to(manager, move, (320, 240), 0.7, stage)
        outs.append(out)
    assert np.array_equal(outs[0], outs[1])


def test_off_quality_and_pause_leave_frame_untouched() -> None:
    manager = make_manager(VfxConfig(quality="off"))
    obs, frame, _ = scene()
    manager.handle_decision(activated("unlimited_void"), 0.0)
    out = frame.copy()
    manager.render(out, obs, 0.5)
    assert np.array_equal(out, frame)


def test_shadow_clone_failure_object_is_reported_as_label() -> None:
    from jutsunami.vfx.effects.shadow_clone import ShadowCloneEffect
    from jutsunami.vfx.sprites import procedural_smoke_sheet
    future: Future = Future()
    future.set_result(CutoutFailure("low-confidence mask (0.31 < 0.7)"))
    effect = ShadowCloneEffect(VfxConfig(), 0.0, np.zeros((10, 10, 3), np.uint8), future,
                               procedural_smoke_sheet())
    effect.render(np.zeros((120, 160, 3), np.uint8), EffectContext(160, 120, 0.1, 0.1, None))
    assert effect.state == "failed" and "low-confidence" in effect.label
