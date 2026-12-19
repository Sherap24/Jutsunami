import pytest
from test_vfx_combo import live_manager, rasengan_at, step
from vfx_helpers import activated

from jutsunami.domain import AppState, Evidence, Observation
from jutsunami.engine import RecognitionEngine
from jutsunami.synthetic import fixture
from jutsunami.temporal import TemporalGate


@pytest.mark.parametrize("other", [0.82, 0.96])
def test_only_clear_winners_count(other):
    gate = TemporalGate()
    for i in range(5):
        pair = [Evidence("shadow_clone", 0.85), Evidence("gear_second", other)]
        gate.update(i / 30, sorted(pair, key=lambda e: -e.score))
    for i in range(5, 10):
        assert gate.update(i / 30, [Evidence("shadow_clone", 0.9)]).state == AppState.RECOGNIZING
    assert gate.update(10 / 30, [Evidence("shadow_clone", 0.9)]).activated


@pytest.mark.parametrize("fps", [6, 15, 30])
@pytest.mark.parametrize("speed", [0.12, 1.7])
def test_flick(fps, speed):
    manager, segmenter = live_manager()
    try:
        manager.handle_decision(activated("rasengan"), 0.0)
        for i in range(fps + 1):
            step(manager, segmenter, rasengan_at(0.27, i / fps), i / fps)
        effect = manager.effects[0]
        assert effect.state == "held"
        for i in range(1, fps // 3 + 1):
            t = 1 + i / fps
            step(manager, segmenter, rasengan_at(0.27 + speed * i / fps, t), t)
            if effect.state == "thrown":
                break
        assert (effect.state == "thrown") == (speed > 1)
        assert manager.stats.dropped_errors == 0
    finally:
        manager.close()


def test_tracking_gap_cannot_throw():
    manager, segmenter = live_manager()
    try:
        manager.handle_decision(activated("rasengan"), 0.0)
        for i in range(31):
            step(manager, segmenter, rasengan_at(0.27, i / 30), i / 30)
        step(manager, segmenter, Observation(1.04), 1.04)
        step(manager, segmenter, rasengan_at(0.7, 1.08), 1.08)
        assert manager.effects[0].state == "held"
    finally:
        manager.close()


def test_live_recognizer_only_scores_five_moves():
    engine = RecognitionEngine()
    active = {"shadow_clone", "kamehameha", "rasengan", "chidori", "gear_second"}
    for label in active | {"unlimited_void"}:
        obs = fixture(label, stage="release")
        assert {item.move_id for item in engine.recognizer.evaluate(obs)} <= active
    for i in range(10):
        assert engine.process(fixture("unlimited_void", i / 30)).activated is None
