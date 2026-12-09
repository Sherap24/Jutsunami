# Phase 2 VFX Evaluation

## What was verified, and how

| Claim | Verification type |
|---|---|
| 120 tests pass, 1 skipped (`test_tracking`, needs MediaPipe) | Run with an ad-hoc stand-in runner (`run_tests_shim.py`) on a Linux VM, Python 3.10. **Not pytest, not ruff, not the target Windows/Python 3.11 environment.** |
| Effects look as intended | Viewed contact sheets rendered from **synthetic fixtures** (`python -m jutsunami.vfx.demo`). Not recorded footage, not a physical webcam. |
| Frame cost | Benchmark below: effect work only, no MediaPipe, no display, 2-vCPU VM. |

**Not verified:** physical webcam; real MediaPipe selfie-segmentation masks; real-hand recognition of the new effects; `--profile` live numbers; effect appearance on real footage; pytest/ruff in the project environment. No frame rate is claimed.

## Benchmark (mean / p95 ms per frame, 30 fps timeline, effect work only)

Machine: Linux 6.8 VM, Python 3.10.12, 2 CPUs. Reproduce: `python -m jutsunami.vfx.benchmark --sizes 320x240,640x480,1280x720,1920x1080`.
Mask gating + cutout (worker thread, once per activation): 2.7 / 10.0 / 18.3 / 52.1 ms at 320x240 / 640x480 / 720p / 1080p.

### 640x480  (mask gating + cutout, off-thread in app: 10.0 ms, once per activation)
| scenario | legacy (Phase 1) | vfx full | vfx low |
|---|---|---|---|
| idle | n/a | 0.14 / 0.23 | 0.10 / 0.28 |
| shadow_clone_transition | 1.49 / 2.99 | 7.32 / 13.85 | 5.58 / 7.93 |
| shadow_clone_hold | 1.49 / 2.99 | 1.36 / 5.90 | 1.03 / 3.93 |
| kamehameha_charge | 1.49 / 2.99 | 2.25 / 3.33 | 2.10 / 2.59 |
| kamehameha_beam | 1.49 / 2.99 | 1.90 / 2.92 | 0.81 / 0.95 |
| unlimited_void | 1.49 / 2.99 | 7.02 / 10.95 | 3.29 / 5.18 |
| gear_second | 1.49 / 2.99 | 4.23 / 7.10 | 3.68 / 5.95 |

### 1280x720  (mask gating + cutout, off-thread in app: 18.3 ms, once per activation)
| scenario | legacy (Phase 1) | vfx full | vfx low |
|---|---|---|---|
| idle | n/a | 0.12 / 0.31 | 0.11 / 0.29 |
| shadow_clone_transition | 1.84 / 2.01 | 23.23 / 44.16 | 11.23 / 16.73 |
| shadow_clone_hold | 1.84 / 2.01 | 4.55 / 18.85 | 3.07 / 14.64 |
| kamehameha_charge | 1.84 / 2.01 | 3.13 / 4.25 | 1.99 / 2.81 |
| kamehameha_beam | 1.84 / 2.01 | 3.81 / 5.13 | 2.30 / 3.85 |
| unlimited_void | 1.84 / 2.01 | 9.84 / 16.17 | 7.83 / 12.39 |
| gear_second | 1.84 / 2.01 | 11.94 / 18.35 | 7.04 / 11.56 |

### 1920x1080  (mask gating + cutout, off-thread in app: 52.1 ms, once per activation)
| scenario | legacy (Phase 1) | vfx full | vfx low |
|---|---|---|---|
| idle | n/a | 0.39 / 1.13 | 0.53 / 1.52 |
| shadow_clone_transition | 5.36 / 8.71 | 37.88 / 64.81 | 24.28 / 32.32 |
| shadow_clone_hold | 5.36 / 8.71 | 10.28 / 33.42 | 6.81 / 25.31 |
| kamehameha_charge | 5.36 / 8.71 | 4.00 / 6.22 | 1.76 / 2.41 |
| kamehameha_beam | 5.36 / 8.71 | 4.12 / 6.59 | 3.29 / 5.74 |
| unlimited_void | 5.36 / 8.71 | 16.61 / 22.73 | 13.34 / 20.09 |
| gear_second | 5.36 / 8.71 | 19.92 / 33.97 | 15.14 / 24.37 |


(The 320x240 table is in the raw benchmark output; rerun the command above.)

## Findings

- Heaviest: the Shadow Clone transition (~0.7 s pop-in). At 720p+ it is about 23 ms mean / 44 ms p95 on this VM, i.e. likely to drop frames there; `--vfx low` roughly halves it, `--vfx off`/`legacy` avoid it. Not optimized further.
- Idle overhead (no effect): 0.14 ms at 640x480.
- Hold, Kamehameha and other effects are cheap at 640x480; Void and Gear cost more at 720p+.
- During development, first full-quality 640x480 means were 17 / 15.6 / 7 ms (clone transition / gear / void); now 7.3 / 4.2 / 7.0.
- **Kamehameha gate ambiguity (fixed 2026-12-08):** an open palm scored 0.80 as a two-finger sign, so the synthetic release pose was ambiguous with shadow_clone and never activated. `two_finger_score` now requires ring and little fingers to be curled; thresholds, margin and cooldown are unchanged, and the demo no longer injects the activation. Real-hand behaviour is untested.
- Segmentation failure, low-confidence masks, missing landmarks, small frames, resolution changes and asset failures are covered by unit tests with fakes; real MediaPipe behavior is untested.

## Limitations

- Clones can be small (~0.55-0.6 scale) when the person's arms are wide in a narrow frame.
- Overlapping a clone onto the live user uses a slower protect-alpha path.
- `config/moves.json` is documentation-only; `RuleConfig.min_score` is unused.

## Live clones and hand jutsus (2026-12-08)

Measured with `run_combo` (synthetic person, ideal mask, segmentation done inline and not
counted), observe + gate + render per frame, mean / p95 ms, Linux VM, 2 CPUs, Python 3.13:

| scenario | 640x480 | 1280x720 |
|---|---|---|
| two live clones | 8.6-11.8 / 11-15 | 24-27 / 30-36 |
| clones + Rasengan | 7.4-9.0 / 10-15 | 19-21 / 26-33 |
| clones + thrown Rasengan | 5.2-7.3 / 7-14 | 15-17 / 17-23 |
| clones + Chidori | 9.0-11.9 / 10-13 | 19-22 / 23-28 |

Ranges are two runs. Real MediaPipe selfie segmentation runs on the worker thread while clones are
visible and is not included; on the user's PC it adds CPU load, which can lower the tracking rate.
