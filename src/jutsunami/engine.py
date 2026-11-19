"""Recognition orchestration independent from camera and UI."""

from .domain import Decision, Observation
from .recognition import RuleRecognizer
from .temporal import TemporalGate


class RecognitionEngine:
    def __init__(
        self,
        recognizer: RuleRecognizer | None = None,
        gate: TemporalGate | None = None,
    ) -> None:
        self.recognizer = recognizer or RuleRecognizer()
        self.gate = gate or TemporalGate()

    def process(self, observation: Observation, enabled: bool = True) -> Decision:
        evidence = self.recognizer.evaluate(observation)
        return self.gate.update(observation.timestamp_s, evidence, enabled)

    def reset(self) -> None:
        self.gate.reset()
