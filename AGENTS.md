# Repository guidance

## Invariants

- Never describe heuristic evidence as model probability or trained accuracy.
- Never claim webcam validation without a recorded, reproducible camera run.
- Preserve the `unknown` outcome, temporal winner margin, and cooldown when adding classes.
- Keep perception, evidence generation, temporal decisions, and presentation separable.
- Do not commit recordings, faces, secrets, downloaded task models, or event logs.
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

