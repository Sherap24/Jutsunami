# Repository guidance

## Invariants

- Never describe heuristic evidence as model probability or trained accuracy.
- Never claim webcam validation without a recorded, reproducible camera run.
- Preserve the `unknown` outcome, temporal winner margin, and cooldown when adding classes
  (cooldown is per move, plus a short global pause after any activation).
- Keep perception, evidence generation, temporal decisions, and presentation separable.
- Do not commit full recordings, event logs, secrets or downloaded task models. Short, owner-approved
  demo clips of real runs belong only in `docs/media/`.
- Use only original procedural effects; do not add copyrighted footage, art, or audio.

## Commands

Set `PYTHONPATH=src` when the package is not installed. Run `python -m pytest -q` and
`python -m compileall -q src tests` after logic changes. Run `python -m ruff check .` when Ruff
is available. Update `PROGRESS.md` and `docs/experiment_log.md` after a verified milestone.

## Evaluation

Synthetic landmarks test code contracts only. Real performance needs labeled recordings from
multiple sessions/participants, with splits grouped by session or participant. Report precision,
recall, macro-F1, false activations per minute, trigger latency, and processing FPS. Preserve raw
results and configuration; never tune on the held-out test split.

## Architecture

Landmark conventions match MediaPipe: 21 xyz points per hand and 33 xyzw points for pose.
Coordinates are normalized image coordinates. A recognizer emits interpretable `Evidence`; only
`TemporalGate` may activate a `Move`. Dynamic moves use named stages.


## Phase 2 handoff (2026-11-19)

Phase 2 (visual effects and Shadow Clone compositing) is next and has not started. Read
`docs/PHASE_2_HANDOFF.md` first; it lists the exact commands, thresholds, reusable files, unverified
items, and the recommended additive architecture.

- Baseline commit `505d33c` on `main`. Branch before changing code (`git switch -c phase-2-effects`).
- Do not rewrite existing modules; add seams and new modules. Keep the 18 existing tests green.
- Effects may only be spawned from `Decision.activated` produced by `TemporalGate`.
- Frames, segmentation masks, clone buffers, faces and recordings stay in memory; never serialize,
  log, or commit them. `serialization.py` stays landmark-only.
- `config/moves.json` is documentation only (nothing loads it) and `RuleConfig.min_score` is unused;
  the effective threshold is `TemporalConfig.min_score`.
- A stand-in test runner is not pytest. Report which runner, interpreter and versions produced a result,
  and never report Ruff as passed unless Ruff ran.
- `logs/events.jsonl` has unexplained activation records; it is not evidence of webcam validation.
- Windows commands: `$env:PYTHONPATH = "src"; python -m jutsunami`, `python -m pytest -q`.

## Phase 2 notes
- New code lives in `src/jutsunami/vfx/`; Phase 1 recognition files are untouched. Recognition emits events
  (`vfx/events.py`); `EffectManager` dispatches to registered effects.
- Run: `python -m jutsunami --vfx full|low|off|legacy [--clone-hold S] [--no-segmentation] [--profile]`; key `V` cycles quality.
- Demo/benchmark: `python -m jutsunami.vfx.demo --out docs/assets/vfx`, `python -m jutsunami.vfx.benchmark`.
- Never claim webcam verification without a real run; see `docs/vfx_evaluation.md`.
- Effects that should be repeated on Shadow Clones read `ctx.clone_views` (see `hand_jutsu.py`).
