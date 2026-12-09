import pytest

from jutsunami.domain import AppState
from jutsunami.engine import RecognitionEngine
from jutsunami.recognition import RuleRecognizer
from jutsunami.synthetic import fixture


@pytest.mark.parametrize(
    ("label", "stage"),
    [("shadow_clone", None), ("unlimited_void", None), ("gear_second", None),
     ("kamehameha", "charge"), ("kamehameha", "release")],
)
def test_fixture_top_candidate(label: str, stage: str | None) -> None:
    evidence = RuleRecognizer().evaluate(fixture(label, stage=stage))
    assert evidence
    assert evidence[0].move_id == label
    if stage:
        assert evidence[0].stage == stage
    assert evidence[0].score >= 0.72


def test_unknown_fixture_is_rejected() -> None:
    evidence = RuleRecognizer().evaluate(fixture("unknown"))
    assert not evidence or evidence[0].score < 0.72


def test_open_palms_are_not_a_shadow_clone_sign() -> None:
    evidence = RuleRecognizer().evaluate(fixture("kamehameha", stage="release"))
    scores = {item.move_id: item.score for item in evidence}
    assert scores["shadow_clone"] < 0.72


def test_kamehameha_charge_then_release_activates_through_the_real_gate() -> None:
    engine = RecognitionEngine()
    activated = []
    for index in range(45):
        stage = "charge" if index < 30 else "release"
        decision = engine.process(fixture("kamehameha", index / 30, stage))
        if decision.state == AppState.ACTIVATED:
            activated.append(decision.activated.id)
    assert activated == ["kamehameha"]


@pytest.mark.parametrize("label", ["rasengan", "chidori"])
def test_hand_jutsus_rank_first_with_a_clear_margin(label: str) -> None:
    evidence = RuleRecognizer().evaluate(fixture(label))
    assert evidence[0].move_id == label and evidence[0].score >= 0.72
    assert evidence[0].score - evidence[1].score >= 0.08


@pytest.mark.parametrize(
    ("label", "stage"),
    [("shadow_clone", None), ("unlimited_void", None), ("gear_second", None),
     ("kamehameha", "charge"), ("kamehameha", "release"), ("unknown", None)],
)
def test_existing_poses_do_not_look_like_hand_jutsus(label: str, stage: str | None) -> None:
    scores = {e.move_id: e.score for e in RuleRecognizer().evaluate(fixture(label, stage=stage))}
    assert scores.get("rasengan", 0.0) < 0.72 and scores.get("chidori", 0.0) < 0.72


def test_two_open_hands_together_are_not_a_rasengan() -> None:
    from jutsunami.domain import Observation
    from jutsunami.synthetic import make_hand, make_pose

    fingers = {"index", "middle", "ring", "pinky"}
    hands = (make_hand((0.3, 0.4), fingers), make_hand((0.36, 0.4), fingers))
    scores = {e.move_id: e.score
              for e in RuleRecognizer().evaluate(Observation(0.0, hands, make_pose()))}
    assert scores["rasengan"] < 0.3


@pytest.mark.parametrize("label", ["rasengan", "chidori"])
def test_hand_jutsus_activate_through_the_real_gate(label: str) -> None:
    engine = RecognitionEngine()
    fired = [d.activated.id for i in range(15)
             if (d := engine.process(fixture(label, i / 30))).state == AppState.ACTIVATED]
    assert fired == [label]


def test_second_kamehameha_can_be_charged_during_cooldown() -> None:
    engine = RecognitionEngine()
    fired: list[float] = []
    t = 0.0
    for _ in range(2):
        for i in range(60):  # 1 s charge, then 1 s release, with no pause in between
            t += 1 / 30
            decision = engine.process(fixture("kamehameha", t, "charge" if i < 30 else "release"))
            if decision.state == AppState.ACTIVATED:
                fired.append(t)
    assert len(fired) == 2
