<div align="center">

# 🌀 Jutsunami

**Browser game** · [Jutsunami Online — play a private hand-sign duel](web/README.md)

### Make the hand sign. Your shadow clones do it too.

Real-time anime-jutsu recognition from your webcam. Six moves, live clones that copy you,
and effects drawn from scratch with OpenCV. Runs fully on your machine.

[![CI](https://github.com/Sherap24/Jutsunami/actions/workflows/ci.yml/badge.svg)](https://github.com/Sherap24/Jutsunami/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue)
![MediaPipe](https://img.shields.io/badge/MediaPipe-0.10.21-0097A7)
![License](https://img.shields.io/badge/license-MIT-green)
![No cloud](https://img.shields.io/badge/runs-100%25%20local-lightgrey)

<img src="docs/media/hero.gif" alt="Real webcam capture: Shadow Clones appear, then every clone makes a Rasengan and a Chidori along with the user" width="560">

<sub>Real webcam capture, not a mock-up. The two clones are cut live from the camera image and copy
every move. Frame rate in this recording is about 6 FPS on the author's laptop (see the HUD).</sub>

[▶ Watch the 23-second demo](docs/media/demo.mp4) · [Quick start](#-quick-start) · [How to perform each jutsu](#-the-jutsus)

</div>

---

## ⚡ What makes it fun

- **Clones that copy you.** Do the Shadow Clone sign and two clones step out of the camera image.
  They stay for 10 seconds and follow your movement, so they *also* hold a Rasengan, throw a
  Chidori or fire a Kamehameha when you do.
- **Six jutsus, chained.** A different jutsu can follow 0.6 s after the previous one. Hold a
  Rasengan in one hand and a Chidori in the other.
- **Throw it.** Charge a Rasengan, then flick your hand to throw the sphere across the frame.
- **Nothing borrowed.** Every effect is procedural: no anime footage, art, audio or models.

## 🎬 In action

All clips below are real captures from a webcam run.

<table>
  <tr>
    <td align="center"><img src="docs/media/clones-rasengan.gif" width="400" alt="Shadow Clones appear and each makes a Rasengan"><br><b>Clones appear, then everyone makes a Rasengan</b></td>
    <td align="center"><img src="docs/media/clones-chidori.gif" width="400" alt="The user and both clones form a Chidori"><br><b>Chidori on the user and both clones</b></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/media/kamehameha.gif" width="400" alt="Kamehameha charge and beam with clones"><br><b>Kamehameha: charge, then beam</b></td>
    <td align="center"><img src="docs/media/two-jutsu.gif" width="400" alt="Rasengan in one hand and Chidori in the other"><br><b>Two jutsus at once: Rasengan and Chidori</b></td>
  </tr>
</table>

## 🥷 The jutsus

Stand far enough back that your shoulders and both hands are in frame, and hold a pose until the
counter on screen fills.

| Jutsu | How to do it |
|---|---|
| **Shadow Clone** (Naruto) | Both hands together at chest height in the middle of the frame; index and middle fingers straight, the other two curled |
| **Rasengan** (Naruto) | One open hand beside you at shoulder height, fingers up, other hand down. Hold it to keep the sphere, close the hand to let it fade, **flick fast** once it is fully charged to throw it |
| **Chidori** (Naruto) | One open hand held low, fingers pointing down. Gripping that wrist with your other hand is fine |
| **Kamehameha** (Dragon Ball) | Open hands together at one side, then within 3 s push them to the centre with arms extended. You can start charging the next one right after a beam |
| **Unlimited Void** (Jujutsu Kaisen) | One hand raised near your face, index finger only |
| **Gear Second** (One Piece) | Two fists, low and wider than your shoulders, elbows bent |

**Combo recipe:** Shadow Clone sign, then Rasengan, then Chidori. The same jutsu needs about 2 s
before it can fire again; a different one only 0.6 s.

Controls: `Space` pause · `R` reset · `L` landmarks · `E` effects · `V` effect quality ·
`C` record · `Q`/`Esc` or the window's X to quit.

## 🚀 Quick start

You need a webcam and **Python 3.11 or 3.12** (3.13 is not supported yet; the pinned MediaPipe
version has only been used on 3.12).

```powershell
git clone https://github.com/Sherap24/Jutsunami.git
cd Jutsunami
npm run dev        # creates .venv, installs everything once, starts the app
```

No Node? Use plain Python:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[vision]"
jutsunami
```

`npm run doctor` checks Python, OpenCV, MediaPipe and camera access. Useful flags:
`--camera 1`, `--vfx low` (lighter effects), `--frozen-clones` (clones keep their first pose),
`--clone-hold SECONDS`, `--width 640 --height 480`, `--profile` (prints per-stage timings on exit).
`npm run record` (or `jutsunami --record`) saves an mp4 of the window to `recordings/`, which is
git-ignored because it shows your camera.

## 🔬 How it works

```mermaid
flowchart LR
    A[Webcam frame] --> B[MediaPipe Holistic<br/>hand + body landmarks]
    B --> C[Geometric features<br/>finger extension, palm direction, scale]
    C --> D[Rule recognizers<br/>evidence per move, never a verdict]
    D --> E[Temporal gate<br/>stability, winner margin,<br/>per-move cooldown, unknown]
    E -->|activated| F[Effect manager]
    A --> G[Live person cut-out<br/>background worker]
    G --> F
    F --> H[Display + optional recording]
```

- **Recognition is heuristic and explainable.** Each rule scores observable geometry (which
  fingers are straight, where the hands are, which way the palm points). Only the temporal gate
  can activate a move, and it requires stable frames, a clear margin over the runner-up, and
  rejects everything else as `unknown`. Scores are heuristic evidence, not model probabilities.
- **Effects follow the hands.** Rasengan and Chidori track the hand that made the pose, charge
  while you hold it and fade when you drop it.
- **Clones are real pixels.** A person mask is computed on a background thread, only while clones
  are on screen. Each clone is re-cut from the newest frame and drawn *behind* your own silhouette,
  and each effect is repeated at the clone's own hand.

More: [architecture](docs/architecture.md) · [research review](docs/research_review.md) ·
[VFX evaluation](docs/vfx_evaluation.md) · [limitations](docs/limitations.md) ·
[experiment log](docs/experiment_log.md)

## 📏 Honest status

- The demo clips are real webcam runs, but this is **not** a measured accuracy study. No
  precision, recall or false-activation rate has been measured; the rules were tuned by hand.
- The recording shows about **6 FPS** end to end on the author's laptop with live clones on, so
  it is a demo, not a production tracker. `--vfx low` and 640x480 help.
- Poses were checked by one person in one room. Lighting, camera angle, skin tone and clothing
  may need threshold changes; two-hand poses can lose a hand to occlusion.
- Automated tests use synthetic landmarks and test code contracts, not real-world accuracy.
- Live clones can lag your movement slightly and need extra CPU.

## 🛠 Development

```powershell
$env:PYTHONPATH = "src"        # not needed after `pip install -e .`
python -m pytest -q
python -m ruff check .
python -m jutsunami.vfx.demo --out docs/assets/vfx    # synthetic effect sheets, no webcam
```

CI runs lint and tests on Python 3.11 and 3.12 for every push. Landmark capture and evaluation
tools (`jutsunami-capture`, `jutsunami-evaluate`) save coordinates only, never video; if you
record data, split train/test by session or person, not by adjacent frames. Adding a move means a
rule in `recognition.py`, an entry in `moves.py` and an effect registered in `vfx/registry.py`.

<details>
<summary>Synthetic test renders (not webcam footage)</summary>

![Synthetic combo render](docs/assets/vfx/combo.jpg)

These come from test fixtures with an ideal person mask and are used to check effects without a
camera.
</details>

## 🙏 Inspiration

Ideas (live clones, staggered smoke, hand-held Rasengan and Chidori, charge-up, flick-to-throw,
activation shockwave) came from reading
[Amaterasu.vision](https://github.com/tripathi0704/Amaterasu.vision),
[Jutsu_Control](https://github.com/Adihtya/Jutsu_Control),
[naruto-shadow-clone-jutsu](https://github.com/nasha-wanich/naruto-shadow-clone-jutsu),
[NinjutsuAR](https://github.com/YousefAyesh/NinjutsuAR) and
[Naruto_Handsign_Classification](https://github.com/yaxan/Naruto_Handsign_Classification).
No code, models, video, audio or images were copied from them.

## ⚖️ Legal

An independent educational fan project. Franchise and technique names only identify cultural
inspiration and belong to their owners. Code is MIT licensed; MediaPipe is used under Apache-2.0.
