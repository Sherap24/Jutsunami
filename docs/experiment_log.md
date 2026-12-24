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

## Online sprint baseline

Linux, Python 3.12.14, MediaPipe 0.10.21. pytest 9.2.0 passed 162 tests, compileall and Ruff 0.16.10 passed. No live webcam. See [sprint log](../SPRINT_PROGRESS.md) for browser checks.

## Jutsunami Online browser verification

Node 24.22.3, Chromium 156, Linux. Clean build and 18 Node tests passed. Five Playwright scenarios passed, including real WebSockets and independent contexts. One match used development sign keys, one supplied synthetic hand coordinates to the real gates. The production model start used fake video. For timing, limitations and the existing demo playback outcome see [SPRINT_PROGRESS.md](../SPRINT_PROGRESS.md). No physical-device validation.

## Palm-up motion

Node 24.22.3 passed 20 tests and Chromium 156 passed two targeted Playwright scenarios. Synthetic cupped-hand landmarks now pass through both browser workers to a KO. Tests include perspective shortening, brief loss, stale motion and fists. No real-world accuracy measurement.

## Cross-genre 1v1 effects

Node 24.22.3 passed 21 tests, including opener rotation over three matches and a pause. Chromium 156 passed six Playwright scenarios in 1.7 minutes. With the dev input fixture, the desktop and phone-sized contexts agreed on both opening attacks, the motion special, the final KO and rematch. A production demo at 390 × 844 showed all three punchlines within the stage and the camera stream stayed inactive. Python 3.12.14 passed 162 tests in 51.69 seconds. No participant reaction, camera accuracy or mobile hardware claim.

## Six Seven wrist comparison

Compared the gate from 292f6fa and the revised gate against the isolated RepCounter from itsMarchus/67-Duels at a258e45. The [comparison](../web/SIX_SEVEN.md) describes all 384 generated cases, source links and reproduction details. Compact swaps improved from 0/48 to 48/48. Uneven resting heights still missed in 2/48 cases. No real-person measurements.

A Chromium 156 production smoke check uncovered that the cached MediaPipe loader failed to reinstall ModuleFactory on the second task. Gave the pose loader a distinct module URL and kept the same WASM binary. An isolated worker on the private build then processed 40 blank 640 × 480 frames with both real models active, no activations. Under concurrent Cloud test load the first dual-model result took 4.05 seconds, subsequent blank frames averaged 118 ms. Physical tracking speed and accuracy remain unknown.

## Project coordination check

Three specialist threads returned scoped handoffs to the orchestrator. Python tomllib parsed all three .codex/agents profiles and their AGENTS.md links resolved. The web suite passed 26 tests. The handoff used live agent threads. Automatic profile discovery in a fresh local client remains untested.

## Online playtest and compact Six Seven waves

With Node 24, replayed ±2.6% cupped palms at a 620 ms period across four sample steps and twelve starting phases. The old crossing threshold exceeded the maximum combined 10.4% change. At 9%, all 48 cases passed, as did the corresponding 48 pose-only cases. All 48 pose-only ±2.2% cases stayed quiet. A negative control with ±15% arm motion opposite ±2% tracking noise failed with only the new travel cutoffs. Requiring each wrist to contribute at least 18% of the crossing fixed this trace. These are development fixtures. See web/SIX_SEVEN.md for limitations.

Local SQLite tested room admission, isolation, expiry and collision handling. During the v3 public check, two synthetic API seats completed a three-round knockout and rematch. A separate HttpTransport pair agreed on first-hit HP. No real camera, recorded hands or public load test was used.
