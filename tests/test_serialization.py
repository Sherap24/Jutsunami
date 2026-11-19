from jutsunami.serialization import observation_from_dict, observation_to_dict
from jutsunami.synthetic import fixture


def test_observation_round_trip() -> None:
    original = fixture("shadow_clone", timestamp_s=1.25)
    restored = observation_from_dict(observation_to_dict(original, "shadow_clone"))
    assert restored.timestamp_s == original.timestamp_s
    assert len(restored.hands) == 2
    assert restored.pose is not None
    assert restored.hands[0].landmarks.shape == (21, 3)
