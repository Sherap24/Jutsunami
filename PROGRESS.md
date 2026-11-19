# Jutsunami progress

Last updated: 2026-11-18

## Current phase

Milestones 0–4 and the feasible documentation portion of Milestone 5 are implemented. The project
is automation-verified but not physically webcam-verified because no camera is exposed.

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
- Added professional setup, methodology, architecture, experiment, limitation, and CV documentation.

## Remaining

- Run live with a physical webcam and tune on development recordings.
- Collect participant/session-separated labeled data and report real precision/recall/F1, false
  activations, trigger latency, FPS, position robustness, and partial-visibility robustness.
- Run Ruff in an environment where declared dev dependencies can be installed.
- Optionally record an original demonstration after consent and validation.

## Blockers

- OpenCV camera index 0: `Camera index out of range`; no camera device is exposed.
- Package download blocked by environment network policy (WinError 10013); Ruff unavailable.
- Git metadata is read-only in this sandbox; `git add`/`git commit` failed because `.git/index.lock`
  could not be created. Source files remain uncommitted.

## Tests and evidence

- `python -m pytest -q`: 18 passed in 1.37 s on the final run.
- `python -m compileall -q src tests`: passed.
- MediaPipe 0.10.14 Holistic constructor/close: passed; XNNPACK CPU delegate created.
- MediaPipe blank-frame inference: passed; returned a valid observation with no landmarks.
- Camera open/read probe: failed (`camera_opened False`, `frame_read False`).
- Synthetic tests are logic verification only, not real-world accuracy.

## Latest verified functionality

All four rules rank their controlled positive fixture first; controlled unknown is below threshold;
Kamehameha cannot activate without a recent charge; ambiguous candidates cannot trigger; cooldown,
pause/reset, validation, and serialization behave as specified.

## Next action

On a webcam-equipped machine, install the declared environment, run `jutsunami`, capture independent
positive and unknown sessions, and execute `jutsunami-evaluate` before changing thresholds.

## Commits

No commit exists. Attempted milestone commit `feat: implement four-franchise Jutsunami MVP`, but
Git failed with `Unable to create .git/index.lock: Permission denied`. On a writable checkout, run:

```powershell
git add .
git commit -m "feat: implement four-franchise Jutsunami MVP"
```

