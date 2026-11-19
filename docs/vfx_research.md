# VFX and segmentation research (Phase 2)

Researched 2026-11-19 with web fetch/search. Only what the pages stated is recorded; anything I could
not read is marked. No third-party code or assets were copied or bundled.

## References inspected

| Reference | Finding | License / terms (as stated on the page) | Decision |
|---|---|---|---|
| [RuthvikJ/RealityFrame](https://github.com/RuthvikJ/RealityFrame) | **Could not be read**: the fetch tool was rate-limited twice and a search returned nothing about it. Its technique, language and license are unknown to me. | Unknown | Not used. Design is based on first principles and the MediaPipe docs. Re-evaluate if someone can read it. |
| [KanaWorks SAKUGA VFX](https://github.com/kanaworksai-hue/kanaworks-sakuga-vfx) | 90 hand-drawn anime-style effects in 9 elements (projectile, impact, column, aura forms). Straight-alpha PNG atlases (2048/1024 px, plus additive-on-black variants) with a `.flipbook.json` sidecar (grid, cell size, frame count, fps, loop, blend mode, pivot, bottom inset). Playback is generic: crop cell `i % cols`, `i // cols`, alpha-blend or add, advance at `fps`. | Assets free for individuals and companies under USD 1M annual revenue, credit required (`VFX: KanaWorks_AI (@KanaWorks_AI)`); modification inside your own work allowed; **redistribution or sale as an asset pack is prohibited**; `tools/`, `unity/`, `godot/`, `web/` code is MIT; full LICENSE.md (Japanese text prevails) governs. | **Best stylistic fit** for cinematic anime effects, but **not bundled** (redistribution in a public repo is risky and the full license was not reviewed). Jutsunami's sprite loader can play user-supplied sheets; the users download them themselves and keep the credit. |
| [PVFX Foundry](https://nerijs.itch.io/pvfx-foundry) | 22 original pixel-art effects, 44 transparent PNG sheets, 96x96 px at 20 FPS, JSON metadata (timing, loop, pivots). | CC0 1.0 (commercial use, modification, redistribution allowed). | Legal to bundle, but **pixel art**; the brief says not to mix pixel art with cinematic effects unless intentional. Not used by default. |
| [Energy Blast Creator](https://github.com/nytmaer/Energy-Blast-Creator) | Single-file HTML5 canvas tool for Kamehameha/Final-Flash-style beams. No export (frame/sprite export only listed as future work). Layers: source flare, aura shell, beam core, glow, particles, shock rings, lightning arcs, noise streaks; Charge / Fire / Full Sequence modes. | MIT | Used as a **design reference only** for beam layering and the charge/fire split. Layers are re-implemented procedurally in Python (no code copied). |
| [pixelfx.io](https://pixelfx.io/) | 244 pixel-art effects, PNG sheets plus Aseprite-style JSON (frame rects, durations, pivots). | Upstream code and effects MIT with notices retained; font licensed separately. | Pixel art; not used by default. Same sheet concepts supported by our loader. |

### Conclusions

1. No reference offers drop-in, redistributable, cinematic (non-pixel) sprite sheets, so the default effects
   are **original procedural effects** (additive glow layers, procedural smoke sprites, particles, trails).
2. The common sprite-sheet playback model (grid atlas, fps, loop, blend mode, pivot) is simple, so the VFX
   subsystem supports it generically (`vfx/sprites.py`). Users may supply their own licensed sheets.
3. Style consistency: every default effect uses the same vocabulary (additive glow + soft smoke + thin
   high-contrast cores) so no pixel-art assets are mixed in.

## Person segmentation options

| Option | Notes | Verdict |
|---|---|---|
| MediaPipe legacy `solutions.selfie_segmentation` | Same legacy Solutions family as the Holistic adapter already in use; the model ships inside the pip wheel (no download). Returns a float person-probability mask. Legacy API; MediaPipe documents it as superseded by Image Segmenter. | **Chosen default** (run once per clone activation, so cost is a one-off hitch, off the camera thread). *Unverified on this machine: MediaPipe is not installed in the development sandbox.* |
| MediaPipe Tasks `ImageSegmenter` | Needs a downloaded model file (e.g. the SelfieSegmenter `.tflite`, 256x256 float16; category or confidence masks). Documented as the current API. | Supported as a future adapter behind the same `PersonSegmenter` interface; not implemented, because models cannot be fetched or committed (`models/*.task` is git-ignored). |
| Holistic `enable_segmentation` | Mask comes from the pose model; adds cost to every frame of the working tracker. | Rejected: would change the verified tracking path and cost each frame. |
| OpenCV GrabCut seeded from pose | CPU, hundreds of ms, poor on cluttered backgrounds. | Rejected as a silent fallback (quality would be hard to guarantee). Instead a **labeled fallback** is shown when segmentation fails. |
| Background subtraction | Needs an empty-background capture first. | Rejected for UX. |
| Generative inpainting/cloning models | Out of scope ("no unnecessary generative AI"). | Not used. |

## Compositing approach

Static captured cutout (BGR crop + float alpha) -> feathered alpha -> scale/offset -> straight alpha blend
onto the live frame, clipped to the frame; an alpha "protect" carve-out keeps the live person unobstructed.
Smoke and energy layers are additive on reduced-resolution glow buffers (blur then upscale) for cost control.
