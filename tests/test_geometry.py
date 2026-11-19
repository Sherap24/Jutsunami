import numpy as np

from jutsunami.domain import Hand, Observation
from jutsunami.geometry import angle


def test_angle_is_safe_for_collapsed_segments() -> None:
    assert angle((0, 0), (0, 0), (1, 1)) == 0.0


def test_domain_rejects_wrong_landmark_shapes() -> None:
    try:
        Hand(np.zeros((20, 3)))
    except ValueError as exc:
        assert "(21, 3)" in str(exc)
    else:
        raise AssertionError("invalid shape accepted")

    try:
        Observation(0.0, pose=np.zeros((33, 3)))
    except ValueError as exc:
        assert "(33, 4)" in str(exc)
    else:
        raise AssertionError("invalid pose accepted")

