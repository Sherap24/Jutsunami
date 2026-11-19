import pytest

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

