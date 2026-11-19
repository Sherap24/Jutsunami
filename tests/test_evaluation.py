import json

from jutsunami.evaluation import evaluate
from jutsunami.serialization import observation_to_dict
from jutsunami.synthetic import fixture


def test_evaluation_reports_metrics(tmp_path) -> None:
    dataset = tmp_path / "fixtures.jsonl"
    rows = [
        observation_to_dict(fixture("shadow_clone", 0.0), "shadow_clone"),
        observation_to_dict(fixture("unlimited_void", 0.1), "unlimited_void"),
        observation_to_dict(fixture("gear_second", 0.2), "gear_second"),
        observation_to_dict(fixture("kamehameha", 0.3, "release"), "kamehameha"),
        observation_to_dict(fixture("unknown", 0.4), "unknown"),
    ]
    dataset.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    result = evaluate(dataset)
    assert result["samples"] == 5
    assert result["accuracy"] == 1.0
    assert result["macro_f1"] == 1.0
    assert result["mean_rule_latency_ms"] >= 0.0

