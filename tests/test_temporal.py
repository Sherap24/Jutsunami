from jutsunami.domain import AppState, Evidence
from jutsunami.temporal import TemporalConfig, TemporalGate


def gate() -> TemporalGate:
    return TemporalGate(TemporalConfig(activation_frames=3, window_frames=5, cooldown_s=1.0))


def test_static_move_needs_consecutive_evidence_then_cooldown() -> None:
    temporal = gate()
    evidence = [Evidence("shadow_clone", 0.9)]
    assert temporal.update(0.0, evidence).state == AppState.RECOGNIZING
    assert temporal.update(0.1, evidence).state == AppState.RECOGNIZING
    decision = temporal.update(0.2, evidence)
    assert decision.state == AppState.ACTIVATED
    assert decision.activated and decision.activated.franchise == "Naruto"
    assert temporal.update(0.3, evidence).state == AppState.COOLDOWN


def test_kamehameha_requires_charge_before_release() -> None:
    temporal = gate()
    release = [Evidence("kamehameha", 0.9, stage="release")]
    for timestamp in (0.0, 0.1, 0.2):
        assert temporal.update(timestamp, release).state != AppState.ACTIVATED
    charge = [Evidence("kamehameha", 0.9, stage="charge")]
    temporal.update(0.3, charge)
    assert temporal.update(0.4, release).state == AppState.RECOGNIZING
    assert temporal.update(0.5, release).state == AppState.RECOGNIZING
    assert temporal.update(0.6, release).state == AppState.ACTIVATED


def test_ambiguous_candidates_do_not_trigger() -> None:
    temporal = gate()
    evidence = [Evidence("shadow_clone", 0.85), Evidence("gear_second", 0.82)]
    for timestamp in (0.0, 0.1, 0.2, 0.3):
        assert temporal.update(timestamp, evidence).state == AppState.RECOGNIZING


def test_pause_and_reset() -> None:
    temporal = gate()
    assert temporal.update(0.0, [], enabled=False).state == AppState.PAUSED
    temporal.reset()
    assert temporal.update(0.1, []).state == AppState.READY



def test_charge_seen_during_cooldown_enables_the_next_release() -> None:
    temporal = gate()
    charge = [Evidence("kamehameha", 0.9, stage="charge")]
    release = [Evidence("kamehameha", 0.9, stage="release")]
    temporal.update(0.0, charge)
    states = [temporal.update(t, release).state for t in (0.1, 0.2, 0.3)]
    assert states[-1] == AppState.ACTIVATED
    assert temporal.update(0.8, charge).state == AppState.COOLDOWN  # charging while cooling down
    states = [temporal.update(t, release).state for t in (1.4, 1.5, 1.6)]
    assert states[-1] == AppState.ACTIVATED


def test_a_different_move_can_follow_quickly_but_the_same_move_waits() -> None:
    temporal = TemporalGate(TemporalConfig(activation_frames=3, cooldown_s=2.0,
                                           global_cooldown_s=0.5))
    clone, rasengan = [Evidence("shadow_clone", 0.9)], [Evidence("rasengan", 0.9)]
    for t in (0.0, 0.1, 0.2):
        decision = temporal.update(t, clone)
    assert decision.state == AppState.ACTIVATED
    assert temporal.update(0.4, rasengan).state == AppState.COOLDOWN  # brief global pause
    states = [temporal.update(t, rasengan).state for t in (0.8, 0.9, 1.0)]
    assert states[-1] == AppState.ACTIVATED
    states = [temporal.update(t, clone).state for t in (1.6, 1.7, 1.8, 1.9)]
    assert AppState.ACTIVATED not in states  # Shadow Clone is still cooling down
    states = [temporal.update(t, clone).state for t in (2.3, 2.4, 2.5)]
    assert states[-1] == AppState.ACTIVATED
