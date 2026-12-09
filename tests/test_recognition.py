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
