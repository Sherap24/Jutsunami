"""Reproducible evaluation for labeled landmark JSONL recordings."""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from .recognition import RuleRecognizer
from .serialization import observation_from_dict


def evaluate(path: Path, threshold: float = 0.72) -> dict[str, object]:
    recognizer = RuleRecognizer()
    truth: list[str] = []
    predicted: list[str] = []
    elapsed: list[float] = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            start = time.perf_counter()
            evidence = recognizer.evaluate(observation_from_dict(row))
            elapsed.append(time.perf_counter() - start)
            truth.append(row["label"])
            prediction = (
                evidence[0].move_id if evidence and evidence[0].score >= threshold else "unknown"
            )
            predicted.append(prediction)
    if not truth:
        raise ValueError("dataset contains no observations")
    labels = sorted(set(truth) | set(predicted))
    metrics: dict[str, dict[str, float | int]] = {}
    for label in labels:
        tp = sum(t == label and p == label for t, p in zip(truth, predicted, strict=True))
        fp = sum(t != label and p == label for t, p in zip(truth, predicted, strict=True))
        fn = sum(t == label and p != label for t, p in zip(truth, predicted, strict=True))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        metrics[label] = {"support": Counter(truth)[label], "precision": precision,
                          "recall": recall, "f1": f1}
    return {
        "samples": len(truth),
        "accuracy": sum(t == p for t, p in zip(truth, predicted, strict=True)) / len(truth),
        "macro_f1": sum(item["f1"] for item in metrics.values()) / len(metrics),
        "mean_rule_latency_ms": 1000 * sum(elapsed) / len(elapsed),
        "per_class": metrics,
        "confusion_pairs": dict(
            Counter(f"{t} -> {p}" for t, p in zip(truth, predicted, strict=True))
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate labeled Jutsunami landmark JSONL")
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--threshold", type=float, default=0.72)
    args = parser.parse_args()
    result = evaluate(args.dataset, args.threshold)
    rendered = json.dumps(result, indent=2)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

