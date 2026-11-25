# Jutsunami

Jutsunami is a local, real-time computer-vision demo that recognizes **observable,
anime-inspired gestures** from a webcam. It combines MediaPipe hand/body landmarks,
interpretable geometric features, a temporal evidence gate, and original OpenCV effects.
It does not claim to understand fictional abilities, and it includes no anime footage,
character art, music, or copied visual assets.

## MVP status

Four franchises have implemented recognition paths:

| Franchise | Move | Observable definition | Method |
|---|---|---|---|
| Naruto | Shadow Clone-inspired Sign | Two close, central hands; index and middle fingers extended | Static hand geometry |
| Dragon Ball | Kamehameha-inspired Wave | Hands together at one side, followed by a central arm extension | Two-stage finite-state sequence |
| Jujutsu Kaisen | Unlimited Void-inspired Sign | Index-only pointing hand held high near the face | Hand + face-relative geometry |
| One Piece | Gear Second-inspired Stance | Two separated low fists with bent arms | Hand + pose geometry |

The recognizers are heuristics, not trained ML models. The automated suite validates software
logic using synthetic landmarks. No real-person accuracy is reported. MediaPipe initialized in
the development environment, but no camera device was exposed, so live webcam behavior remains
an explicit validation requirement.

## Quick start

Python 3.11 or 3.12 is recommended.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[vision,dev,eval]"
jutsunami
```

On macOS/Linux, activate with `source .venv/bin/activate`. If camera 0 is not the intended
device, run `jutsunami --camera 1`. The application does not use a cloud service.

Controls:

- `Space`: pause/resume recognition
- `R`: reset temporal state
- `L`: toggle landmark overlay
- `E`: toggle effects
- `Q` or `Esc`: clean exit

Camera failures return a nonzero exit code with a human-readable message.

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

- 18 automated tests passed on Python 3.12.6 (final run: 1.37 seconds).
- MediaPipe 0.10.14 Holistic initialized successfully on CPU.
- Controlled fixtures exercise all four moves, unknown rejection, ambiguity rejection,
  Kamehameha stage ordering, cooldown, pause/reset, landmark validation, serialization, and metrics.
- A MediaPipe inference on a blank frame passed and returned a valid no-landmark observation.
- Physical webcam read failed because this execution environment exposes no camera.
- Ruff could not run locally because it is not installed and outbound package installation is
  blocked; the declared dev environment includes it.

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


## Phase 2 visual effects

Flags: `--vfx {full,low,off,legacy}`, `--clone-hold SECONDS`, `--no-segmentation`, `--profile`.
Keys: `V` cycles VFX quality, `E` toggles effects, `R` resets. Synthetic demo sheets:
`python -m jutsunami.vfx.demo --out docs/assets/vfx`. Details: `docs/vfx_evaluation.md`.

## Running with npm (Windows-friendly)

The project is Python; `package.json` only wraps it. `npm run dev` creates `.venv` if needed,
installs dependencies once, and starts the app. Extra flags go after `--`:
`npm run dev -- --vfx low --width 1280 --height 720`. Other scripts: `setup`, `test`, `lint`,
`demo`, `benchmark`, `doctor` (checks Python, OpenCV, MediaPipe and camera access).
If the project lives in OneDrive and installs misbehave, set `JUTSUNAMI_VENV` to a folder
outside OneDrive before running. On Windows the camera is opened with DirectShow first.
