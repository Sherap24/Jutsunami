# Phase 2 handoff: Visual Effects and Shadow Clone Compositing

Prepared 2026-11-19. Audience: the next agent (or human) starting Phase 2. Nothing in Phase 2 has
been implemented; this document describes the Phase 1 MVP as it exists and how to extend it safely.

**Honesty statement.** No physical-webcam verification is claimed by this handoff. See
[section 6](#6-tests-results-and-unverified-functionality), especially the unexplained
`logs/events.jsonl` in 6.4.

---

## 1. Current architecture and repository structure

Local Python app: OpenCV camera -> MediaPipe Holistic -> detector-neutral `Observation` -> rule
recognizer (`Evidence`) -> `TemporalGate` (`Decision`) -> OpenCV HUD + one procedural effect.
Perception, evidence, temporal decision and presentation are separate modules; keep it that way
(`AGENTS.md` invariant).

```
.github/workflows/ci.yml   CI (py3.11/3.12): pip install -e ".[vision,dev,eval]"; ruff; pytest; compileall
AGENTS.md                  Repository invariants and commands
PROGRESS.md                Status log
README.md                  Setup, controls, move table, legal notes
config/moves.json          DOCUMENTATION ONLY - no code loads it (verified by grep)
docs/                      architecture, implementation_plan, limitations, research_review,
                           experiment_log, PHASE_2_HANDOFF (this file)
pyproject.toml             hatchling build; deps; pytest/ruff config; console scripts
src/jutsunami/
  __main__.py              python -m jutsunami -> cli.main
  cli.py                   argparse (--camera, --log) -> app.run
  app.py                   Interactive loop: capture, flip, track, decide, effect, HUD, keys, event log
  tracking.py              HolisticTracker (MediaPipe Holistic adapter), TrackerUnavailable
  domain.py                Frozen dataclasses: Hand, Observation, Evidence, Move, Decision; AppState enum
  geometry.py              angle, distance, ramp_up/down, clamp01, weighted_mean
  features.py              finger extension, fist/point/two-finger scores, hand_center/scale, torso_scale
  recognition.py           RuleRecognizer: four per-frame evidence rules; RuleConfig
  temporal.py              TemporalGate + TemporalConfig: threshold, margin, stability, sequence, cooldown
  engine.py                RecognitionEngine = RuleRecognizer + TemporalGate
  moves.py                 MOVES registry (id, name, franchise, color_bgr, description)
  presentation.py          draw_landmarks, draw_effect, draw_hud
  capture.py               Labeled landmark capture to JSONL (no video stored)
  serialization.py         Observation <-> JSON dict
  evaluation.py            Per-class metrics over labeled JSONL
  synthetic.py             Deterministic landmark fixtures (logic tests only)
tests/                     7 files, 18 tests (see 6.2)
```

`.gitignore` excludes `.venv/`, caches, `logs/`, `data/captures/`, `models/*.task`, `reports/*.png`.
The `.venv/` directory contains only pip (verified): earlier work used system Python 3.12.6.

Domain contract: `Observation(timestamp_s, hands: tuple[Hand,...], pose: (33,4)|None, frame_size)`.
Hands are 21x3 normalized xyz; pose is 33x4 (x, y, z, visibility). **An Observation carries no
image and no segmentation mask.**

## 2. Entry points and commands

Windows PowerShell from the repo root (the user's machine; `.venv` is a Windows venv):

```powershell
$env:PYTHONPATH = "src"                       # needed unless `pip install -e .` was run
python -m jutsunami                           # run the app, camera 0
python -m jutsunami --camera 1 --log logs/events.jsonl
python -m jutsunami.capture unknown --output data/captures/session-01.jsonl   # SPACE record, Q quit
python -m jutsunami.evaluation data/captures/session-01.jsonl --output reports/session-01.json
python -m pytest -q
python -m compileall -q src tests
python -m ruff check .                        # only if ruff is installed
```

Full install on a networked machine: `python -m pip install -e ".[vision,dev,eval]"`, which also
creates the `jutsunami`, `jutsunami-capture`, `jutsunami-evaluate` console scripts. Python
`>=3.11,<3.14`. Versions previously recorded (experiment log, not re-verified by me): Python 3.12.6,
NumPy 1.26.4, OpenCV 4.11.0, MediaPipe 0.10.14, pytest 9.0.3.

App controls: `Space` pause, `R` reset gate, `L` landmarks, `E` effects, `Q`/`Esc` quit.
Exit codes: 0 normal, 2 camera failed to open, 3 camera stopped returning frames, 4 tracker
unavailable. Events are appended to `logs/events.jsonl` on activation only.

## 3. Gestures, recognition algorithms, thresholds

Scores are heuristic evidence in [0,1], **not probabilities**. Only `TemporalGate` may activate.

### 3.1 Moves (`moves.py`, `recognition.py`)

| id | Franchise | Observable definition | Needs |
|---|---|---|---|
| `shadow_clone` | Naruto | Two close, central hands, index+middle extended | exactly 2 hands |
| `kamehameha` | Dragon Ball | stage `charge` (hands together at one side) then stage `release` (central, extended) | exactly 2 hands; pose optional |
| `unlimited_void` | Jujutsu Kaisen | One index-pointing hand high near the face | >=1 hand; nose landmark optional |
| `gear_second` | One Piece | Two separated low fists, bent arms | exactly 2 hands; pose optional |

Rule weights (weighted mean; ramps are `ramp_up(value, bad, good)` / `ramp_down(value, good, bad)`).
`d/torso` means inter-hand distance divided by `torso_scale`.

- **shadow_clone**: two_fingers (min over hands) 0.45; proximity `ramp_down(d/torso, 0.15, 0.7)` 0.25;
  centrality `ramp_down(|cx-0.5|, 0.06, 0.24)` 0.15; chest height `ramp_down(|cy-0.48|, 0.08, 0.3)` 0.15.
- **unlimited_void** (best hand by point score): pointing 0.55; near_face 0.30 (nose distance/torso
  `ramp_down(.,0.2,1.1)` if nose visibility>0.5, else 0.6*high+0.4*central); high `ramp_down(cy,0.18,0.55)` 0.15.
- **gear_second**: fists (min) 0.45; separation `ramp_up(d/torso,0.8,1.8)` 0.25; low (mean of
  `ramp_up(cy,0.45,0.72)`) 0.18; bent arms 0.12 (from elbow extension if mean arm visibility>0.45, else constant 0.55).
- **kamehameha**: both stage scores computed, higher one emitted.
  charge = together `ramp_down(d/scale,0.12,0.65)` 0.4, open hands 0.2, side `ramp_up(|cx-0.5|,0.12,0.3)` 0.25,
  mid height `ramp_down(|cy-0.58|,0.08,0.3)` 0.15.
  release = together 0.35, open hands 0.15, central `ramp_down(|cx-0.5|,0.05,0.2)` 0.25,
  extended 0.25 (mean elbow extension `ramp_up(angle,90,165)` if visible, else `ramp_down(cy,0.32,0.65)`).

Features (`features.py`): finger extension = 0.65 * straightness (min of MCP-PIP-DIP angle ramp 100->165 deg
and PIP-DIP-TIP ramp 100->160 deg) + 0.35 * reach (`|wrist-tip|/palm_size`, ramp 1.05->1.75).
`torso_scale` = shoulder width if >0.04, else 3x mean hand scale (min 0.15) with >=2 hands, else 0.3.
Handedness is deliberately unused by the rules.

### 3.2 Temporal gate (`temporal.py`, `TemporalConfig`)

| Parameter | Value | Meaning |
|---|---|---|
| `min_score` | 0.72 | Evidence below this is "unknown" (dropped) |
| `margin` | 0.08 | Winner must lead runner-up, else `RECOGNIZING` "Ambiguous" |
| `activation_frames` | 6 | Consecutive qualifying frames of the same move (and stage) |
| `window_frames` | 8 | History deque length |
| `cooldown_s` | 2.0 | No activation after one fires |
| `sequence_timeout_s` | 2.5 | A `release` needs a `charge` seen within this window |

Kamehameha stays `RECOGNIZING` on `charge`, and on `release` without a recent charge. History is
cleared on activation and pause. Frame counts, not seconds, define stability (FPS-dependent).

### 3.3 Other configurable values

- `HolisticTracker`: detection/tracking confidence 0.55 each, `model_complexity=1`,
  `smooth_landmarks=True`, `refine_face_landmarks=False`. Segmentation is not enabled.
- `evaluation.evaluate(path, threshold=0.72)` / `--threshold`.
- `capture --every N` (default 3).

### 3.4 Configuration caveats (do not assume these work)

- `config/moves.json` is **not loaded** by any code. Changing it changes nothing.
- `RuleConfig.min_score` (0.72) is stored but **unused**; the effective threshold is
  `TemporalConfig.min_score`. `evaluate()` uses its own `threshold` argument.
- Rule ramp bounds and weights are literals inside `recognition.py`; there is no tuning file.
- No threshold has been calibrated on real data (`docs/limitations.md`).

## 4. Current visual effects and known shortcomings

Implementation: `presentation.draw_effect(frame, decision, elapsed_s)` in `presentation.py`, driven
from `app.run`. On `AppState.ACTIVATED` the loop stores `effect_started` and `effect_decision`
(plain locals in `run`). Each frame it draws, for 1.2 s: 5 expanding concentric circles and 12
rotating rays around the **frame center**, in `Move.color_bgr`, blended with
`cv2.addWeighted(overlay, 0.55, frame, 0.45)`. Draw order: landmarks -> effect -> HUD (opaque 112 px
top bar). All four moves use the same shape; only the color differs. Effects are original/procedural
(no franchise assets), as required.

Known shortcomings (relevant to Phase 2):

1. No per-move effect; no Shadow Clone visual at all.
2. No person segmentation anywhere (`grep -i "segmentation\|mask" src` finds nothing). Compositing
   needs a person mask that does not exist yet.
3. No frame history/ring buffer; the app discards each frame after display.
4. Effect is anchored to screen center, not to the hands or body; it ignores landmarks.
5. `frame.copy()` of the full frame on every effect frame (cost not measured).
6. Effect state is local to `app.run`; there is no effect object, lifecycle, registry or config.
   Effect duration (1.2 s) is shorter than cooldown (2.0 s) and unrelated to it.
7. `app.run` is a monolithic camera loop with no frame-source abstraction, so the live path cannot
   be exercised headlessly; only camera-open failure and `draw_effect`/`draw_hud` smoke rendering are tested.
8. The HUD bar can cover the top of the frame where effects/clones may need to render.
9. Visual quality on real footage has never been assessed.

## 5. Camera, MediaPipe, landmark and segmentation integration points

- **Camera**: `app.run` (`cv2.VideoCapture(camera)`, mirrors the frame with `cv2.flip(frame, 1)`
  *before* tracking) and `capture.main` (same pattern). No resolution/FPS configuration is set.
- **MediaPipe**: `tracking.HolisticTracker.process(frame_bgr, timestamp_s)` converts BGR->RGB, calls
  `mp.solutions.holistic.Holistic(...).process`, and returns an `Observation`. Hands come from
  `left_hand_landmarks` / `right_hand_landmarks`; pose from `pose_landmarks` (x, y, z, visibility).
  The model is created in `__init__`, closed in `close`/`__exit__`. The adapter is the only place MediaPipe
  types exist; keep it that way. Because the frame is mirrored before inference, Holistic's
  "Left"/"Right" labels likely refer to the mirrored view; rules avoid handedness for this reason.
- **Landmarks**: conventions are MediaPipe's (21 hand, 33 pose xyzw, normalized image coordinates).
  Drawing is in `presentation.draw_landmarks` (hand and a subset of pose connections).
- **Segmentation (not implemented)**: the Holistic result is discarded except for hands and pose.
  *Unverified by me because MediaPipe is not installed in the handoff environment*: MediaPipe 0.10.x
  Holistic exposes `enable_segmentation` / `smooth_segmentation` constructor options and a
  `segmentation_mask` result field (float mask, frame-sized). Confirm against the installed version
  before relying on it, and check mask quality and cost on real footage.
- **Serialization**: `serialization.py` stores landmarks only. It must not be extended to store images
  or masks (privacy invariant).

## 6. Tests, results and unverified functionality

### 6.1 Results reproduced in this handoff (2026-11-19)

Environment of the run: Linux VM, **Python 3.10.12**, NumPy 2.2.6, OpenCV 5.0.0. MediaPipe, pytest
and Ruff are **not installed**, and package installation was refused by the network proxy (HTTP 403).
The project's Windows `.venv` cannot execute there and contains no packages anyway.

| Check | Result | Caveat |
|---|---|---|
| Existing tests via an ad-hoc stand-in runner (NOT pytest) | 17 passed, 0 failed, 1 skipped | Skipped: `tests/test_tracking.py` (mediapipe missing). Runner was a throwaway script outside the repo that emulates `parametrize`, `importorskip`, `monkeypatch`, `capsys`, `tmp_path`. Python 3.10 is outside `requires-python`. |
| Syntax compile of all 24 `src`/`tests` files (in-memory `compile()`) | 0 failures | Not the `compileall` command itself. |
| `ruff check .` | **NOT RUN** | Ruff unavailable. |
| Manual line-length scan (>100 chars, Ruff E501 limit) | 0 hits in src/tests | Not a lint pass: import order, UP, B, SIM rules are unchecked. |
| CI workflow | **Never executed** | Repository has no remote. |

### 6.2 Results claimed earlier (by the previous agent; not re-run by me)

`python -m pytest -q` -> 18 passed in 1.37 s (Python 3.12.6, pytest 9.0.3); `compileall` passed;
MediaPipe 0.10.14 Holistic constructor/close and blank-frame inference passed; camera index 0 probe
failed. The counts agree with the 18 test functions I enumerated.

### 6.3 What the 18 tests cover (all synthetic landmarks; contract checks only)

`test_app` (3): camera-open failure returns 2; HUD/effect render non-empty; four franchises present.
`test_evaluation` (1): metrics on fixtures. `test_geometry` (2): safe angle; domain shape validation.
`test_recognition` (6): each move/stage ranks first >=0.72 on its fixture; unknown fixture rejected.
`test_serialization` (1): round trip. `test_temporal` (4): consecutive frames then cooldown; Kamehameha
needs charge; ambiguity blocks; pause/reset. `test_tracking` (1): blank-frame MediaPipe inference
(skipped when MediaPipe is missing).

### 6.4 Unverified, including an unexplained log

Not verified by any recorded, reproducible run: live webcam capture, real landmark quality, real-hand
recognition accuracy, threshold suitability, false activations/min, trigger latency, end-to-end FPS,
Kamehameha on a real person, effect appearance on real footage, `jutsunami-capture` and
`jutsunami-evaluate` on real data, CI, Python 3.11, installed-package console scripts.

**Unexplained artifact:** `logs/events.jsonl` (git-ignored, untracked) holds 11 activation records,
2026-11-18 21:30:56 to 21:33:38 UTC (shadow_clone x5, unlimited_void x3, gear_second x3, no
kamehameha), with scores 0.725 to 0.942. Only `app.run` writes this file, and the records postdate the
last `PROGRESS.md` edit (20:54), which says no camera was exposed. This suggests `app.run` was run
with some live input on the user's machine, but there is no recording, capture file, configuration or
note, so it is **not** accepted as verification and the origin is unknown. Ask the user what it was.
Do not delete it and do not commit it.

## 7. Files to reuse (do not rewrite)

| File | Why / how to extend |
|---|---|
| `domain.py` | Frozen contracts. Add new types alongside; do not change `Observation`/`Hand` shapes. |
| `tracking.py` | Keep as the sole MediaPipe adapter. Extend (optionally) to also return a mask, preferably via a new return type, not by changing `Observation`. |
| `temporal.py`, `engine.py` | The only activation path. Do not add triggers elsewhere. Consume `Decision.activated`. |
| `recognition.py`, `features.py`, `geometry.py`, `moves.py` | Recognition is out of Phase 2 scope; leave thresholds alone until real data exists. |
| `presentation.py` | Keep `draw_landmarks` and `draw_hud`. Replace or wrap `draw_effect` behind a new effects layer rather than editing in place. |
| `serialization.py`, `capture.py`, `evaluation.py` | Unchanged; must stay free of image/mask storage. |
| `synthetic.py` | Extend with synthetic frames/masks for deterministic compositing tests. |
| `tests/` | Keep passing; add new tests beside them. |
| `app.py` | Refactor only to introduce seams (frame source, effect manager); preserve controls, exit codes and the clean-up `finally`. |

## 8. Recommended Phase 2 architecture

Recommendations only; none are implemented. Keep changes additive and the existing 18 tests green.

1. **Frame bundle.** New module (e.g. `perception.py`): `FrameBundle(frame_bgr, observation, person_mask | None, timestamp_s)`.
   The tracker returns it; recognition still receives only `Observation`. Mask is `float32/uint8 HxW`
   aligned to the already-mirrored frame.
2. **Frame source seam.** A small `FrameSource` protocol (camera, video file, synthetic) so the main loop and
   compositing can be tested headlessly. `app.run` keeps its signature.
3. **Effects package** (e.g. `effects/`): `Effect` protocol with `update(now)`, `render(canvas, ctx)`, `finished`;
   an `EffectManager` that spawns from `Decision.activated` (registry keyed by `move_id`), owns lifecycle,
   and takes an `EffectConfig` dataclass (duration, clone count, offsets, opacity, feather, delay) consistent
   with `TemporalConfig`/`RuleConfig`. Lifetime must not depend on the cooldown.
4. **Shadow Clone compositor.** Ring buffer of recent `(frame, mask)` (time-bounded, about 1 s; downscale for
   cost). On activation, composite N semi-transparent, offset, optionally time-delayed copies of the masked person
   *behind* the live person using a feathered alpha edge; fade out. Original procedural styling only
   (tint, outline, particles); no copyrighted art. Render order: live frame -> clones -> procedural effects ->
   landmarks -> HUD.
5. **Mask fallback.** If no usable mask, skip the clone effect and fall back to the existing procedural
   effect or show a HUD message; never fake a mask. Add a quality gate (e.g. minimum mask area).
6. **Other moves.** Give each move its own procedural effect in the registry; start with Shadow Clone only.
7. **Performance budget.** Measure FPS before/after enabling segmentation and compositing on the real machine;
   keep the existing smoothed FPS display. Avoid per-frame full-frame copies and unbounded buffers.
8. **Testing.** Deterministic tests using synthetic frames/masks and an injected clock: lifecycle, ring-buffer
   bounds, mask-absent fallback, blend invariants (counts/statistics, not golden images), `E`-toggle, and that
   effects spawn only from `AppState.ACTIVATED`.
9. **Config.** Prefer dataclasses. If `config/moves.json` is to become real, wire and test it, or delete it; do not
   leave it as misleading documentation.
10. **Privacy.** Frames, masks and clone buffers stay in memory; never written to disk or committed.

Suggested order: (a) bundle + frame-source seams with no behavior change; (b) enable segmentation behind a
flag and verify the mask on a camera; (c) clone compositor with synthetic tests; (d) per-move effects;
(e) a recorded, reproducible camera run to earn any webcam claim.

## 9. Git state

- Branch: `main`. No remote configured. No upstream.
- Baseline commit (the Phase 1 MVP exactly as found): `505d33c89218f3f2038d5fb07c9f7cdbd3f9681f`
  ("feat: implement four-franchise Jutsunami MVP"). This was the repository's first commit; before it,
  the repo had no commits and every file was untracked.
- Handoff commit: the commit directly after the baseline that adds this file and the `PROGRESS.md`,
  `AGENTS.md` and `docs/experiment_log.md` updates. Its hash cannot be written inside itself; run
  `git log -1 --format=%H -- docs/PHASE_2_HANDOFF.md`.
- Working tree at handoff: clean apart from git-ignored files (`.venv/`, `logs/`, `__pycache__/`,
  `.pytest-tmp/`, `.pytest_cache/`).
- Repository housekeeping debris: the handoff environment could not delete files inside `.git`, so
  renamed finished lock files (`.git/stale-*`) and `.git/objects/*/tmp_obj_*` leftovers exist; both
  grow with each commit made there. `git fsck` reported no problems. They are harmless and safe to remove
  from the user's own terminal when no git process is running. `git gc` may also clear temp objects.

## 10. Instructions to resume safely

1. `cd` to the repo; run `git status` and `git log --oneline`. Expect branch `main`, clean tree, baseline
   `505d33c` followed by the handoff commit. If anything else is present, stop and reconcile before editing.
2. Read in order: `AGENTS.md`, `PROGRESS.md`, this file, `docs/architecture.md`, `docs/limitations.md`.
3. Prepare an environment with network access: `python -m pip install -e ".[vision,dev,eval]"` (Python 3.11 or 3.12).
   Run `python -m pytest -q`, `python -m compileall -q src tests`, `python -m ruff check .`. Record the *real*
   outputs; expect 18 passed (earlier claim). If Ruff reports findings, record them and fix only lint, separately.
4. Ask the user about `logs/events.jsonl` (6.4) and whether a webcam is available. Without a working camera,
   work only on logic, synthetic tests and documentation, and say so.
5. Create a branch (`git switch -c phase-2-effects`) before changing code. Commit small, additive steps.
6. Do not: rewrite the app or recognizer; change thresholds without real session-separated data; activate effects
   outside `TemporalGate`; describe heuristic scores as probabilities; store, commit or log frames, masks, faces,
   recordings or `logs/`; add copyrighted footage, art or audio; claim webcam validation without a recorded,
   reproducible camera run (record camera model, OS, resolution, FPS, steps, outcome in `docs/experiment_log.md`).
7. After each verified milestone update `PROGRESS.md` and `docs/experiment_log.md`, rerun the three checks, and
   state exactly what was and was not run.
8. If git operations fail with `index.lock` or `File exists` in a restricted environment, do not delete a lock a
   running git might hold; confirm no git process runs, then rename it aside.

## Remaining blockers

- No verified physical webcam run (and the origin of `logs/events.jsonl` is unexplained).
- Ruff and pytest were not run by me in the project's Python 3.11/3.12 environment (stand-in runner only).
- CI never run (no remote).
- No segmentation implementation or verified MediaPipe segmentation behavior.
- No labeled real recordings; thresholds uncalibrated.
