# Implementation plan and status

## Completed baseline

1. Research feasible landmark and temporal approaches; select one move path per franchise.
2. Define validated detector-neutral hand/pose observations.
3. Implement MediaPipe Holistic tracking and OpenCV visualization.
4. Implement continuous geometric evidence with scale and visibility handling.
5. Add unknown threshold, winner margin, stability window, ordered sequence, and cooldown.
6. Integrate the interactive HUD, original effect, controls, event log, and graceful failures.
7. Add coordinate capture, JSONL serialization, evaluation metrics, and synthetic regressions.
8. Document setup, architecture, research, experiments, limitations, and truthful CV bullets.

## Real-data validation plan

1. Record at least three sessions per move and three `unknown` sessions from each participant.
2. Include transitions, ordinary conversation gestures, varied distance, left/right position,
   lighting, partial visibility, and camera height.
3. Freeze one or more complete sessions/participants as test data before tuning thresholds.
4. Report per-class precision/recall/F1, macro-F1, unknown recall, false activations/minute,
   activation latency, landmark dropout, and end-to-end FPS.
5. Inspect confusion and evidence-component distributions; adjust definitions on development data.
6. Repeat the untouched test once. Preserve configuration and report artifacts.

## Model escalation criterion

Train a random forest on normalized static landmarks only if rules show systematic within-class
variation that capture data covers. Compare it to rules under the same grouped split. Evaluate an
LSTM/GRU/TCN only after enough independent sequences exist to avoid frame leakage and only for
dynamic classes. Keep a negative/unknown class and calibrate rejection on development data.

