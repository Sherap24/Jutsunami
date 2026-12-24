# Jutsunami progress

Last updated: 2026-11-19

## Current phase

Phase 1 (MVP) is complete and committed as baseline `505d33c`. **Phase 2 (visual effects and Shadow
Clone compositing) has not started**; a full handoff is in [docs/PHASE_2_HANDOFF.md](docs/PHASE_2_HANDOFF.md).
The project is automation-verified only. It is **not** physically webcam-verified by any recorded,
reproducible run.

## Completed

- Researched MediaPipe, gesture repositories, anime-specific demos, temporal segmentation, and
  licensing; selected an explainable four-franchise scope.
- Built modular camera/tracking, geometry, recognition, temporal, UI/effect, logging, capture,
  serialization, and evaluation components.
- Implemented Shadow Clone-inspired, Kamehameha-inspired, Unlimited Void-inspired, and Gear
  Second-inspired paths.
- Added explicit unknown rejection, ambiguity margin, ordered sequence validation, consecutive-frame
  stability, cooldown, reset/pause, overlay/effect toggles, and clean resource release.
- Added deterministic synthetic fixtures and 18 automated tests.
- Added setup, methodology, architecture, experiment, limitation, and CV documentation.
- 2026-11-19: committed the MVP baseline and wrote the Phase 2 handoff (no application code changed).

## Remaining

- Phase 2: segmentation, frame history, effects layer, Shadow Clone compositor (see handoff section 8).
- Run live with a physical webcam, record the run, and tune only on development recordings.
- Collect participant/session-separated labeled data; report real precision/recall/F1, false
  activations/min, trigger latency, FPS, position and partial-visibility robustness.
- Run Ruff and pytest in a networked Python 3.11/3.12 environment and record the real output.
- Push to a remote so the CI workflow can run for the first time.

## Blockers

- No camera was exposed to the sessions that produced this handoff; no camera verification was done.
- `logs/events.jsonl` (git-ignored) contains 11 activation records from 2026-11-18 21:30-21:33 UTC that
  postdate the "no camera" note. Origin unexplained; not accepted as verification. Ask the user.
- Package installs are blocked in the handoff environment (proxy HTTP 403): Ruff, pytest and MediaPipe
  were unavailable there.
- Git cannot delete files inside `.git` in that environment: leftover `.git/stale-*` lock files and
  `tmp_obj_*` files exist (harmless; see handoff section 9).
- Early commits were made before a git identity was configured; history was later rewritten under the repository owner's identity.

## Tests and evidence

Reproduced 2026-11-19 (Linux VM, Python 3.10.12, NumPy 2.2.6, OpenCV 5.0.0; MediaPipe/pytest/Ruff absent):

- Existing 18 tests via an ad-hoc stand-in runner (**not pytest**): 17 passed, 0 failed, 1 skipped
  (`test_tracking`, MediaPipe missing).
- Syntax compile of 24 src/test files: 0 failures. `ruff check .`: **not run**. A manual >100-character
  scan found no hits but is not a lint pass.

Claimed earlier, **not re-run in this handoff**: `python -m pytest -q` 18 passed in 1.37 s (Python
3.12.6, pytest 9.0.3); MediaPipe 0.10.14 Holistic init and blank-frame inference passed; camera
index 0 probe failed at that time.

Synthetic tests are logic verification only, not real-world accuracy.

## Latest verified functionality

All four rules rank their controlled positive fixture first; controlled unknown is below threshold;
Kamehameha cannot activate without a recent charge; ambiguous candidates cannot trigger; cooldown,
pause/reset, validation, and serialization behave as specified (synthetic landmarks only).

## Next action

Start Phase 2 by following [docs/PHASE_2_HANDOFF.md](docs/PHASE_2_HANDOFF.md) section 10: verify git state,
reproduce the checks in a networked environment, resolve the `events.jsonl` question, then branch.

## Commits

- `505d33c89218f3f2038d5fb07c9f7cdbd3f9681f` on `main`: `feat: implement four-franchise Jutsunami MVP`
  (first commit; baseline).
- Next commit on `main`: Phase 2 handoff (this file, `AGENTS.md`, `docs/PHASE_2_HANDOFF.md`,
  `docs/experiment_log.md`). Find its hash with `git log -1 --format=%H -- docs/PHASE_2_HANDOFF.md`.

## Phase 2 status (branch `phase-2-effects`, local commits only, nothing pushed)

Implemented: `src/jutsunami/vfx/` (registry, lifecycle, sprites, compositing, segmentation, placement,
Shadow Clone, Kamehameha charge + beam, Unlimited Void, Gear Second), integrated in `app.py`
(`--vfx {full,low,off,legacy}`, `--clone-hold`, `--no-segmentation`, `--profile`, key `V`).
Tests: 120 passed, 1 skipped via an ad-hoc runner on a Linux VM (not pytest/ruff).
See `docs/PHASE_2_PLAN.md`, `docs/vfx_research.md`, `docs/vfx_evaluation.md`.

Unverified: physical webcam, real MediaPipe masks, real-hand recognition, live FPS, pytest/ruff on Windows.
Kamehameha/shadow_clone ambiguity: fixed 2026-12-08 (see below).

## 2026-11-25 run fixes
- `npm run dev` failed because the repo had no `package.json`; added npm wrappers (`scripts/dev.mjs`).
- `.venv` contained only pip (dependencies never installed there); the launcher installs them.
- Camera opens via DirectShow/MSMF fallback; added `--width/--height/--fps`; `npm run doctor`.
- Not verified on Windows or a webcam from this environment.

## 2026-12-08 release preparation

- Pinned `mediapipe==0.10.21` (0.10.14 was not offered to pip on the Windows PC; later releases drop
  `mp.solutions`), capped NumPy < 2 and OpenCV
  < 4.12, and limited Python to 3.11-3.12.
- Fixed the two-finger score so open palms no longer count; charge-then-release now activates
  Kamehameha through the real gate on synthetic fixtures.
- Added opt-in recording (`--record`, key `C`, `npm run record`) and quit on window close.
- Ruff 0.16.9 clean; pytest 130 passed, 1 failed (`test_tracking`, wrong MediaPipe version in that
  Linux environment). Python 3.13 there is outside the supported range.
- Not verified: install of the pinned set on Windows, the video writer codec, webcam behaviour, CI.
- `logs/events.jsonl` origin is still unconfirmed; it is not counted as webcam validation.

## 2026-12-08 combos: Rasengan, Chidori, live clones

- New moves `rasengan` and `chidori` (rules in `recognition.py`, fixtures in `synthetic.py`). An
  open hand is scored by its least extended finger, and a second open hand beside it vetoes both
  moves, so Kamehameha, Shadow Clone and the other fixtures stay below threshold.
- `vfx/effects/hand_jutsu.py`: hand-tracked sphere/lightning with charge level, grace period,
  fade-out, activation shockwave, and flick-to-throw for the Rasengan.
- Live Shadow Clones: while clones are visible, `LiveFeed` segments the newest camera frame on the
  worker thread (one request in flight); clones are re-cut from it and drawn behind the user's
  live silhouette. Clones publish `CloneView`s and Rasengan, Chidori and Kamehameha are repeated
  on every clone at the clone's own hand. `--frozen-clones` restores the snapshot clones.
  Default clone hold is now 10 s.
- Temporal gate: the 2 s cooldown is now per move, with a 0.6 s pause across all moves, so jutsus
  can be chained. Kamehameha charge is tracked during cooldown and the sequence timeout is 3 s:
  a back-to-back second Kamehameha failed before this change and fires now (regression test).
- Tests: ruff clean; 161 of 162 pass in the cloud workspace (Python 3.13, pytest 9.1.1); the failure is
  `test_tracking`, which needs the pinned MediaPipe. Synthetic only.
- Not verified: real-hand behaviour of the new poses, real MediaPipe masks for live clones, live
  frame rate on the user's PC.

## Online sprint

See [SPRINT_PROGRESS.md](SPRINT_PROGRESS.md) for the browser sprint on codex/jutsunami-online-v1. Python baseline passes 162 pytest cases.

The browser vertical slice now includes private duels, camera setup, practice, Aura Overload, Six Seven, results and rematches. See [web/README.md](web/README.md) for two-device testing. Physical webcam recognition remains unverified.

Browser follow-up: Six Seven now has a dedicated palms-up motion rule and solo drill. See SPRINT_PROGRESS.md.

The browser game now opens each 1v1 with two original comedy attacks. The third gag opens the rematch. Watch demo plays all five attacks without a camera. The full browser suite passed six scenarios. See [the sprint log](SPRINT_PROGRESS.md) for limitations.

Six Seven now accepts smaller alternating movements and can follow wrists via a local pose model if fingers disappear. [The comparison](web/SIX_SEVEN.md) documents source projects, controlled results and physical testing limits.

Jutsunami Online now has project-specific instructions for a main orchestrator and three on-demand specialist agents. See [project roles](AGENTS.md#jutsunami-online-orchestration).

## Browser project update

[Public friend playtest](web/PLAYTEST.md) launched on Sites. Six Seven now accepts smaller two-hand motions and rejects a noisy resting-hand regression. See [sprint verification](SPRINT_PROGRESS.md) and [current handoff](NEXT_SESSION.md). The preceding desktop project history is separate.
