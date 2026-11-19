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

