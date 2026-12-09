import numpy as np
import pytest
from vfx_helpers import DT, activated, charging, make_manager, play, scene

from jutsunami.domain import AppState, Decision, Evidence
from jutsunami.vfx import EffectManager, VfxConfig, event_from_decision
from jutsunami.vfx.effects.base import Effect
from jutsunami.vfx.events import EffectEvent
from jutsunami.vfx.manager import FrameBuffer
from jutsunami.vfx.registry import EffectRegistry

MOVES = ("shadow_clone", "kamehameha", "unlimited_void", "gear_second")


def test_events_are_derived_only_from_gate_decisions() -> None:
    ev = event_from_decision(activated("shadow_clone"), 1.0)
    assert ev == EffectEvent("activated", "shadow_clone", 1.0, None, 0.9)
    ch = event_from_decision(charging(), 2.0)
    assert ch is not None and ch.kind == "charging" and ch.move_id == "kamehameha"
    release = Decision(AppState.RECOGNIZING, Evidence("kamehameha", 0.9, stage="release"))
    other = Decision(AppState.RECOGNIZING, Evidence("shadow_clone", 0.9))
    for decision in (release, other, Decision(AppState.READY), Decision(AppState.COOLDOWN),
                     Decision(AppState.PAUSED)):
        assert event_from_decision(decision, 0.0) is None


@pytest.mark.parametrize("move", MOVES)
def test_activation_spawns_the_matching_effect(move) -> None:
    manager = make_manager()
    obs, frame, _ = scene()
    manager.observe_frame(frame, obs, 0.0)
    manager.handle_decision(activated(move), 0.05)
    assert [e.move_id for e in manager.effects] == [move]
    assert manager.stats.spawned == 1


@pytest.mark.parametrize("move", MOVES)
def test_effects_are_cleaned_up_after_their_duration(move) -> None:
    manager = make_manager(VfxConfig(clone_hold_s=4.0))
    obs, frame, _ = scene()
    manager.observe_frame(frame, obs, 0.0)
    manager.handle_decision(activated(move), 0.05)
    assert manager.render(frame.copy(), obs, 0.1) == 1
    out = play(manager, obs, frame, 0.2, 9.0, dt=0.1)
    assert manager.effects == [] and manager.stats.active == []
    assert np.array_equal(out, frame)  # nothing left drawn


def test_disabled_unknown_and_off_do_nothing() -> None:
    obs, frame, _ = scene()
    only_void = VfxConfig(enabled_effects=frozenset({"unlimited_void"}))
    manager = make_manager(only_void)
    manager.handle_decision(activated("shadow_clone"), 0.0)
    manager.dispatch(EffectEvent("activated", "not_a_move", 0.0), 0.0)
    assert manager.effects == []
    off = make_manager(VfxConfig(quality="off"))
    off.observe_frame(frame, obs, 0.0)
    off.handle_decision(activated("gear_second"), 0.0)
    assert len(off.frames) == 0 and off.effects == [] and off.render(frame.copy(), obs, 0.1) == 0


def test_no_stacking_while_active_then_respawn_after() -> None:
    manager = make_manager()
    obs, frame, _ = scene()
    manager.observe_frame(frame, obs, 0.0)
    manager.handle_decision(activated("gear_second"), 0.1)
    manager.handle_decision(activated("gear_second"), 0.2)  # gesture held past gate cooldown
    assert manager.stats.spawned == 1
    play(manager, obs, frame, 0.3, 4.0, dt=0.1)
    assert manager.effects == []
    manager.handle_decision(activated("gear_second"), 5.0)
    assert manager.stats.spawned == 2


def test_respawn_cooldown_blocks_instant_repeat() -> None:
    manager = make_manager(VfxConfig(respawn_cooldown_s=1.0, gear_duration_s=0.2))
    obs, frame, _ = scene()
    manager.handle_decision(activated("gear_second"), 0.0)
    play(manager, obs, frame, 0.0, 0.5, dt=0.1, observe=False)
    assert manager.effects == []
    manager.handle_decision(activated("gear_second"), 0.5)
    assert manager.stats.spawned == 1  # still inside respawn_cooldown_s
    manager.handle_decision(activated("gear_second"), 1.2)
    assert manager.stats.spawned == 2


def test_failing_factory_and_failing_effect_do_not_crash() -> None:
    obs, frame, _ = scene()

    class Exploding(Effect):
        move_id = "gear_second"

        def render(self, frame, ctx):
            raise RuntimeError("boom")

        def finished(self, now):
            return False

    class Fine(Effect):
        move_id = "unlimited_void"
        drawn = 0

        def render(self, frame, ctx):
            Fine.drawn += 1

        def finished(self, now):
            return False

    registry = EffectRegistry()
    registry.register("gear_second", lambda e, c, s, n: Exploding(c, n))
    registry.register("unlimited_void", lambda e, c, s, n: Fine(c, n))

    def bad_factory(e, c, s, n):
        raise ValueError("nope")

    registry.register("shadow_clone", bad_factory)
    manager = EffectManager(VfxConfig(), registry)
    manager.handle_decision(activated("shadow_clone"), 0.0)
    assert manager.stats.dropped_errors == 1 and "spawn shadow_clone" in manager.stats.last_error
    manager.handle_decision(activated("gear_second"), 0.1)
    manager.handle_decision(activated("unlimited_void"), 0.1)
    manager.render(frame.copy(), obs, 0.2)
    assert [e.move_id for e in manager.effects] == ["unlimited_void"] and Fine.drawn == 1
    assert manager.stats.dropped_errors == 2


def test_kamehameha_charge_then_fire_reuses_one_effect() -> None:
    manager = make_manager()
    obs, frame, _ = scene("kamehameha", stage="charge")
    for i in range(5):
        manager.observe_frame(frame, obs, i * DT)
        manager.handle_decision(charging(), i * DT)
        manager.render(frame.copy(), obs, i * DT)
    assert len(manager.effects) == 1 and manager.effects[0].state == "charge"
    effect = manager.effects[0]
    manager.handle_decision(activated("kamehameha", "release"), 0.2)
    assert manager.effects == [effect] and effect.state == "fire"
    play(manager, obs, frame, 0.25, 2.0, dt=0.1, observe=False)
    assert manager.effects == []


def test_kamehameha_fizzles_when_charge_stops() -> None:
    manager = make_manager()
    obs, frame, _ = scene("kamehameha", stage="charge")
    manager.handle_decision(charging(), 0.0)
    manager.render(frame.copy(), obs, 0.0)
    assert manager.render(frame.copy(), obs, 0.2) == 1
    assert manager.render(frame.copy(), obs, 1.0) == 0  # no charging event for > timeout


def test_missing_landmarks_never_crash_any_effect() -> None:
    _, frame, _ = scene()
    for move in MOVES:
        manager = make_manager()
        manager.observe_frame(frame, None, 0.0)
        manager.handle_decision(activated(move, "release" if move == "kamehameha" else None), 0.0)
        for i in range(12):
            manager.render(frame.copy(), None, i * 0.1)
        assert manager.stats.dropped_errors == 0, (move, manager.stats.last_error)


def test_hands_only_and_pose_only_observations_are_handled() -> None:
    from jutsunami.domain import Observation
    obs, frame, _ = scene("gear_second")
    variants = (Observation(0.0, obs.hands, None, obs.frame_size),
                Observation(0.0, (), obs.pose, obs.frame_size))
    for variant in variants:
        for move in ("gear_second", "unlimited_void", "kamehameha"):
            manager = make_manager()
            manager.handle_decision(activated(move), 0.0)
            for i in range(8):
                manager.render(frame.copy(), variant, i * 0.1)
            assert manager.stats.dropped_errors == 0, (move, manager.stats.last_error)


def test_resolution_change_mid_effect_is_survivable() -> None:
    manager = make_manager()
    obs, frame, _ = scene()
    manager.observe_frame(frame, obs, 0.0)
    manager.handle_decision(activated("shadow_clone"), 0.05)
    for i, size in enumerate([(320, 240), (640, 480), (160, 120), (1280, 720), (320, 240)]):
        big, _ = scene(size=size)[1:3]
        manager.render(big.copy(), obs, 0.1 + i * 0.3)
        assert manager.stats.dropped_errors == 0, manager.stats.last_error


def test_frame_buffer_samples_bounds_copies_and_clears_on_resize() -> None:
    cfg = VfxConfig(buffer_interval_s=0.1, buffer_max_frames=3)
    buf = FrameBuffer(cfg)
    obs, frame, _ = scene()
    assert buf.maybe_push(0.0, frame, obs) and not buf.maybe_push(0.05, frame, obs)
    frame[:] = 7  # caller keeps drawing overlays on its array
    assert buf.select(0.0, 1.0).frame.max() != 7  # buffer holds a clean copy
    for t in (0.1, 0.2, 0.3, 0.4):
        buf.maybe_push(t, scene()[1], obs)
    assert len(buf) == 3
    buf.maybe_push(0.6, np.zeros((100, 100, 3), np.uint8), obs)
    assert len(buf) == 1  # resolution change drops stale frames


def test_frame_selection_prefers_complete_landmarks_then_recency() -> None:
    from jutsunami.domain import Observation
    cfg = VfxConfig()
    buf = FrameBuffer(cfg)
    obs, frame, _ = scene()
    blind = Observation(0.0, (), None, obs.frame_size)
    buf.maybe_push(0.0, frame, obs)
    buf.maybe_push(0.2, frame, blind)
    assert buf.select(0.3, 1.0).t == 0.0  # better landmarks beat recency
    assert buf.select(5.0, 0.5).t == 0.2  # nothing in window: fall back to newest
    assert FrameBuffer(cfg).select(0.0, 1.0) is None


def test_set_config_off_clears_and_reset_clears() -> None:
    manager = make_manager()
    obs, frame, _ = scene()
    manager.observe_frame(frame, obs, 0.0)
    manager.handle_decision(activated("gear_second"), 0.0)
    manager.set_config(VfxConfig(quality="off"))
    assert manager.effects == [] and len(manager.frames) == 0
    manager.set_config(VfxConfig())
    manager.handle_decision(activated("gear_second"), 1.0)
    manager.reset()
    assert manager.effects == []


def test_quality_cycle_order() -> None:
    cfg = VfxConfig()
    assert [cfg.cycle_quality().quality, cfg.cycle_quality().cycle_quality().quality,
            cfg.cycle_quality().cycle_quality().cycle_quality().quality] == ["low", "off", "full"]
