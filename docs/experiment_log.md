# Experiment log

## 2026-11-18 — Environment and dependency probe

- Python 3.12.6; NumPy 1.26.4; OpenCV 4.11.0; MediaPipe 0.10.14; pytest 9.0.3.
- Outbound package installation failed with Windows socket error 10013. System packages were used.
- MediaPipe Holistic initialized and closed successfully with the CPU XNNPACK delegate.
- Camera index 0 failed to open: OpenCV reported `Camera index out of range`.
- Ruff is not installed and could not be downloaded. No lint-pass claim is made.

## 2026-11-18 — Synthetic contract calibration

- Command: `$env:PYTHONPATH='src'; python -m pytest -q`
- Initial result: 13 passed in 0.22 seconds. Expanded final result: 18 passed in 1.37 seconds.
- Covered: each move/stage is the top candidate at threshold, controlled unknown rejection,
  ordered Kamehameha stages, consecutive evidence, ambiguity rejection, cooldown, pause/reset,
  invalid input shapes, serialization, evaluator metrics, camera failure, UI rendering, and the
  four-franchise registry.
- A real MediaPipe inference call on a blank 160x120 frame returned a well-formed no-landmark
  observation, exercising the frame conversion and missing-detection path.
- Interpretation: software rules behave on deterministic constructed coordinates. This is not a
  dataset, training result, camera test, robustness study, or human recognition accuracy.

## Pending real-world experiment

No camera was exposed, and the repository contains no legitimate labeled recordings. Precision,
recall, macro-F1, false activations/minute, trigger latency, end-to-end FPS, camera-position
robustness, and partial-visibility robustness therefore remain unmeasured. Use the capture and
evaluation commands in the README with session-separated data.

## 2026-11-18 — Repository milestone

- Git repository initialized on branch `main`.
- Commit attempt failed because sandbox policy makes `.git` read-only; Git could not create
  `.git/index.lock`. All deliverables are present as uncommitted files and exact commit commands
  are preserved in `PROGRESS.md`.

