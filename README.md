# Jutsunami

Perform anime-inspired hand signs at your webcam and watch the effect appear. Jutsunami runs
locally and combines MediaPipe hand/body landmarks, interpretable geometric rules, a temporal
evidence gate, and original OpenCV effects (including Shadow Clones cut from your own camera
image). It includes no anime footage, character art, music, or copied visual assets.

<!-- DEMO VIDEO: paste the github.com/user-attachments/... URL on its own line here -->

![Synthetic renders of the four effects](docs/assets/preview.jpg)

*The image above is a synthetic render from test fixtures with an ideal segmentation mask. It is
not webcam footage and does not show recognition accuracy.*

## Quick start (Windows)

Requires Python 3.11 or 3.12 (not 3.13: the pinned MediaPipe version is needed).

With Node.js installed, `npm run dev` creates `.venv`, installs dependencies once and starts the
app. Without Node:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[vision]"
jutsunami
```

On macOS/Linux, activate with `source .venv/bin/activate`. `npm run doctor` checks Python,
OpenCV, MediaPipe and camera access. If camera 0 is not the intended device, use `--camera 1`.
No cloud service is used.

## How to perform each move

Sit or stand far enough back that your shoulders and both hands are in frame. Hold a pose until
the counter on screen fills. These tips describe the rules in `recognition.py`.

| Move | How to do it |
|---|---|
| Shadow Clone (Naruto) | Both hands close together in the middle of the frame at chest height; index and middle fingers straight, ring and little fingers curled |
| Unlimited Void (Jujutsu Kaisen) | One hand raised near your face, only the index finger straight |
| Gear Second (One Piece) | Two fists, low in the frame and well apart (wider than your shoulders), elbows bent |
| Kamehameha (Dragon Ball) | 1) Open hands together at one side, at lower-chest height. 2) Within 2.5 s, bring them together to the centre with arms extended |

Controls: `Space` pause, `R` reset, `L` landmarks, `E` effects, `V` effect quality, `C` start/stop
recording, `Q`/`Esc` or closing the window to exit.

Effect flags: `--vfx {full,low,off,legacy}`, `--clone-hold SECONDS`, `--no-segmentation`,
`--profile`, `--width/--height/--fps`. With npm, put them after `--`:
`npm run dev -- --vfx low`. If the project lives in OneDrive and installs misbehave, set
`JUTSUNAMI_VENV` to a folder outside OneDrive.

## Recording a demo

```powershell
npm run record                    # or: jutsunami --record
jutsunami --record my-take.mp4    # choose the file
```

Recording is off unless requested. Files go to `recordings/` (git-ignored) because they show your
camera image. Playback speed follows the wall clock. The codec is printed when recording starts;
H.264 (`H264`/`avc1`) plays in browsers, while an `mp4v` file should be converted first:
`ffmpeg -i in.mp4 -c:v libx264 -crf 28 -pix_fmt yuv420p out.mp4`.

## Limitations

- The recognizers are hand-written heuristics, not trained models.
- No accuracy, false-activation rate or live frame rate has been measured.
- There is no recorded, reproducible webcam validation yet.
- Automated tests use synthetic landmarks. See [limitations](docs/limitations.md).

## Moves and methods

Four franchises have implemented recognition paths:

| Franchise | Move | Observable definition | Method |
|---|---|---|---|
| Naruto | Shadow Clone-inspired Sign | Two close, central hands; index and middle fingers extended | Static hand geometry |
| Dragon Ball | Kamehameha-inspired Wave | Hands together at one side, followed by a central arm extension | Two-stage finite-state sequence |
| Jujutsu Kaisen | Unlimited Void-inspired Sign | Index-only pointing hand held high near the face | Hand + face-relative geometry |
| One Piece | Gear Second-inspired Stance | Two separated low fists with bent arms | Hand + pose geometry |

## Data capture and evaluation

Capture landmark coordinates (video frames are not saved):

```powershell
jutsunami-capture unknown --output data/captures/session-01.jsonl
jutsunami-capture shadow_clone --output data/captures/session-01.jsonl
jutsunami-evaluate data/captures/session-01.jsonl --output reports/session-01.json
```

Record independent sessions and split by session or participant. Do not randomly split adjacent
frames: that leaks nearly identical samples across train/test. Include substantial `unknown`
coverage and ordinary transitional motion.

## Development

```powershell
$env:PYTHONPATH = "src"
python -m pytest -q
python -m compileall -q src tests
python -m ruff check .
```

The source tree separates tracking (`tracking.py`), geometric features (`features.py`),
per-frame rules (`recognition.py`), temporal decisions (`temporal.py`), presentation, capture,
and evaluation. See [architecture](docs/architecture.md), [research review](docs/research_review.md),
[experiment log](docs/experiment_log.md), and [limitations](docs/limitations.md).

## Verified results

- 2026-12-08, Linux, Python 3.13, ruff 0.16.9, pytest 9.1.1: ruff passed and 130 tests passed.
  The MediaPipe tracking test failed there because that environment has a newer MediaPipe without
  the `solutions` API; this is why the version is now pinned. The pinned set was not installed in
  that environment.
- 2026-11-18, Windows, Python 3.12.6: MediaPipe 0.10.14 Holistic initialised on CPU and handled a
  blank frame.
- VFX timing and what was and was not checked: [VFX evaluation](docs/vfx_evaluation.md).

These are engineering contract checks, not evidence of real-world recognition accuracy.

## Contributions suitable for a CV

- Built a modular, local landmark-recognition pipeline spanning four gesture classes, combining
  scale-normalized geometric evidence with temporal hysteresis and explicit unknown rejection.
- Implemented a finite-state dynamic gesture recognizer with stage-order validation, stability
  windows, winner margins, and cooldown suppression.
- Added privacy-conscious landmark capture, session-aware evaluation tooling, synthetic regression
  fixtures, and an OpenCV interface with procedural effects and event logging.

## Legal and attribution

This is an independent educational fan project. Franchise and technique names identify cultural
inspiration and belong to their respective owners. Jutsunami code is MIT licensed. MediaPipe is
used under Apache-2.0; no source code or assets were copied from the reviewed fan projects.
