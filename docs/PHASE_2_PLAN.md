# Phase 2 plan: cinematic VFX and Shadow Clones

Status is tracked in `PROGRESS.md`. Baseline: commit `505d33c`; handoff: see `docs/PHASE_2_HANDOFF.md`.

## Constraints discovered

- Development sandbox: Linux VM, Python 3.10, NumPy, OpenCV; **no MediaPipe, pytest, Ruff**, no network
  installs, no camera. The user's machine (Windows, Python 3.12) is the real target.
- Therefore everything must be testable with synthetic frames/masks/landmarks; the MediaPipe segmenter
  adapter is written but cannot be exercised here.

## Architecture (additive; recognition code untouched)

```
RecognitionEngine -> Decision --event_from_decision--> EffectEvent
                                                         |
camera frame -> FrameBuffer (clean copies)               v
Observation  -> LandmarkHistory           EffectManager (registry, lifecycle, cooldown, cleanup)
                                                         |
                       +-------------+-------------------+---------------+
                       v             v                   v               v
                 ShadowClone    Kamehameha        UnlimitedVoid     GearSecond
                 (segment once  (hand-anchored    (landmark spot-   (body-anchored
                  async; cutout  charge + beam)     light darkening)   aura/steam/trails)
                  placement)
shared: compositing.py (alpha/additive/clip), sprites.py (sheet loader+cache, procedural smoke),
        segmentation.py (MediaPipe adapter, quality gate), placement.py (pure clone layout)
```

Package: `src/jutsunami/vfx/`. App changes are limited to `app.py` (wiring, flags, profiling), `cli.py`
(flags) and the HUD controls string. Gesture thresholds are not changed.

## Milestones

1. Research + docs (this commit).
2. VFX core (config, events, compositing, sprites, registry, manager) + tests.
3. Shadow Clone (segmentation gate, placement, smoke transition, labeled fallback) + tests.
4. Kamehameha, Unlimited Void, Gear Second + tests.
5. App integration, quality switch, profiling, benchmark, fixture demo + visual artifacts.
6. Documentation (`vfx_evaluation.md`), run/demonstration instructions, final regression run.

## Verification policy

Verified means one of: *unit/fixture test run in the sandbox*, *recorded-footage run* (none exist),
*physical webcam run* (none by this agent). Each is reported separately in `docs/vfx_evaluation.md`.
