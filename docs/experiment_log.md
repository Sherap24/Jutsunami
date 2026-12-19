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


## 2026-11-19 — Phase 2 handoff checks

- Baseline commit `505d33c` created on `main` (first commit; MVP unchanged).
- Environment: Linux VM, Python 3.10.12, NumPy 2.2.6, OpenCV 5.0.0. MediaPipe, pytest and Ruff were
  missing and installs were refused (proxy HTTP 403).
- Ran the 18 existing tests through an ad-hoc stand-in runner (not pytest): 17 passed, 1 skipped
  (`test_tracking`, MediaPipe missing), 0 failed. Compiled all 24 src/test files: 0 syntax errors.
  Ruff was not run; no lint-pass claim is made. Python 3.10 is outside `requires-python`.
- Found `logs/events.jsonl` with 11 activation records (2026-11-18 21:30-21:33 UTC) of unexplained
  origin. No recording or capture accompanies it, so it is not counted as webcam verification.
- No physical webcam run was performed or verified in this step.

## 2026-12-08 - Release preparation checks

- Linux, Python 3.13.18, OpenCV 5.0.0, NumPy 2.5.3, ruff 0.16.9, pytest 9.1.1.
- `ruff check .` passed; `compileall` passed; pytest: 130 passed, 1 failed (`test_tracking`: the
  installed MediaPipe has no `solutions` API).
- Synthetic fixtures only. No camera, no recording of a person, no accuracy measurement.

## 2026-12-08 — Combos (synthetic)

- Reproduced the reported Kamehameha issue on fixtures: charge 1 s, release 1 s, repeated
  immediately. Before: 1 activation of 2. After (charge tracked during cooldown, 3 s window): 2.
- Combo fixture (Shadow Clone, Rasengan, throw, Chidori) through the real recognizer and gate:
  activations in order; Rasengan fired 0.9 s after the clones (was 2.2 s with the global cooldown).
- Clone replication check: additive-glow pixels with clones vs without were 6916/4413 (Rasengan),
  12059/7407 (Chidori), 35442/22131 (Kamehameha charge) at 640x480.
- Effect cost (observe + gate + render, synthetic, 2-CPU VM, segmentation cost excluded): mean
  7-12 ms at 640x480 and 17-27 ms at 1280x720 with two live clones.


## 2026-12-18 - M1 Windows webcam responsiveness

On an Intel i7-1260P (16 logical CPUs), Windows 11, Python 3.12.6, MediaPipe 0.10.21,
OpenCV 4.11.0 and NumPy 1.26.4, the default tracker skips the unused face mesh. On
Windows with at least eight logical CPUs, each XNNPACK inference delegate uses four
threads. No threshold, pose model, resolution, segmentation or rendering changes.

Method: DirectShow camera 0, 640x480 at 30 requested and reported, mirrored, no recording.
Alternate HolisticTracker(pose_hands=False) and HolisticTracker() with a fresh manager and
tracker per six-second window. Discard 2.5 s. Use PerfStats around read/flip, tracker,
observe/recognition, render/landmarks and HUD/imshow/waitKey(1). For clone windows only,
feed Shadow Clone evidence (0.99) to a separate TemporalGate starting after 0.4 s until
activation and dispatch that decision. Count actual CloneView objects. This exercises
real segmentation and rendering, not sign detection accuracy. Other gestures were not
dispatched. FPS = 1000 / mean loop ms. No event, frame or mask files.

| Mode | Tracker | Frames | Hands observed (total) | Views/frame | Track mean ms | Loop mean / p95 ms | FPS |
|---|---|---:|---:|---:|---:|---:|---:|
| Off | Stock | 34 | 55 | 0 | 92.38 | 103.12 / 132.37 | 9.7 |
| Off | M1 | 80 | 157 | 0 | 30.41 | 43.41 / 51.09 | 23.0 |
| Low, clones | Stock | 32 | 20 | 2 | 95.29 | 107.89 / 135.96 | 9.3 |
| Low, clones | M1 | 92 | 28 | 2 | 25.54 | 37.84 / 48.51 | 26.4 |
| Full, idle | Stock | 35 | 35 | 0 | 93.49 | 100.21 / 126.14 | 10.0 |
| Full, idle | M1 | 89 | 104 | 0 | 30.60 | 39.42 / 48.23 | 25.4 |
| Full, clones | Stock | 30 | 50 | 2 | 95.71 | 114.89 / 137.26 | 8.7 |
| Full, clones | M1 | 70 | 140 | 2 | 30.28 | 50.56 / 60.77 | 19.8 |

The first full clone pair had zero placed views despite active segmentation (stock
102.16 / 127.26 ms, M1 40.99 / 50.83 ms). Excluded from the two-clone result.
The second pair had two views per frame and recent masks throughout. Movement varied.
These short runs measure processing throughput, not sensor-to-screen latency or sustained
thermal performance. Recording overhead and live recognition accuracy remain unmeasured.

In a separate identical-input check, process the same 25 mirrored camera frames in memory
using each fresh tracker. Pose, hand coordinates and handedness matched exactly on 25/25
frames, with hands present in 20. After four warm-up frames, tracker mean / p95 was
63.17 / 71.05 ms stock and 36.63 / 37.27 ms M1. No images retained.

## Five-move build

Windows Python 3.12.6, pytest 9.2.0, 176 passed. All five retained moves activated individually through the engine on synthetic landmarks. The last pre-change log included all five. No live FPS measurement for this build.
