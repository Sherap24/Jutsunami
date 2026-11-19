# Architecture

## Data flow

```mermaid
flowchart LR
    C[OpenCV camera] --> H[MediaPipe Holistic]
    H --> O[Observation: hands + pose]
    O --> F[Scale-normalized features]
    F --> R[Rule recognizer]
    R --> E[Ranked evidence]
    E --> T[Temporal gate]
    T -->|ready / recognizing / unknown| U[OpenCV HUD]
    T -->|activated| V[Procedural effect + JSONL event]
```

The domain boundary is `Observation`: tracker-specific objects never enter recognition code.
That makes prerecorded landmarks, alternate detectors, and tests interchangeable.

## Modules

| Module | Responsibility |
|---|---|
| `domain.py` | Validated immutable observations, evidence, moves, decisions, and UI states |
| `tracking.py` | Lazy MediaPipe Holistic initialization and landmark conversion |
| `geometry.py` | Safe angles, distances, ramps, weighted evidence |
| `features.py` | Finger extension, fist/index/two-finger patterns, scale, arm extension |
| `recognition.py` | Explainable per-frame evidence for the four MVP paths |
| `temporal.py` | Threshold, ambiguity margin, stability, ordered stages, cooldown |
| `engine.py` | Recognition orchestration |
| `presentation.py` | Landmark overlay, HUD, original energy-lattice effects |
| `capture.py` | Labeled coordinate capture without storing images |
| `evaluation.py` | Per-class metrics and rule latency on labeled JSONL |

## Decision semantics

Scores are **heuristic evidence in [0, 1]**, not calibrated probabilities. A frame is unknown if
no score reaches 0.72. A winner must exceed the runner-up by 0.08. Static gestures need six
consecutive qualifying frames. Kamehameha additionally requires a recent `charge` stage before
six `release` frames. A two-second cooldown prevents repeated activation.

The temporal interface already generalizes to longer combos: add a declarative stage sequence or
prefix tree without changing tracking or UI contracts. A learned classifier could later implement
the same `Evidence` interface after a participant/session-separated evaluation justifies it.

## Coordinate strategy

Finger straightness combines joint angles and wrist-to-tip reach, avoiding assumptions that an
extended finger always points upward. Inter-hand distances are divided by visible shoulder width;
when pose is absent, hand scale provides a conservative fallback. Face proximity uses the nose
landmark only when visible. Pose visibility gates arm-angle evidence.

## Failure handling

Imports do not open hardware. Camera open/read failures return distinct nonzero codes. Missing
MediaPipe raises an actionable `TrackerUnavailable`. Malformed landmarks fail at the domain
boundary. Cleanup releases camera, closes MediaPipe, and destroys windows in `finally` blocks.

