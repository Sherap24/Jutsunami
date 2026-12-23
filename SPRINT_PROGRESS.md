# Sprint checkpoints

- Audited main e0d4b55, both unmerged branches and existing assets. Created codex/jutsunami-online-v1. Python 3.12.14, MediaPipe 0.10.21, pytest 9.2.0: 162 passed. Compilation and Ruff 0.16.10 passed. Includes blank-frame tracking, no physical webcam. Bootstrapped pinned local model download and browser package.

- Server checkpoint. TypeScript passed and all eight server tests passed, including simultaneous finish, replay, reconnect, rematch and real socket transport.

- Vision checkpoint. 17/17 Node tests passed (9 synthetic vision cases) and strict TS passed. Isolated production worker smoke in headless Chromium with fake camera and software WebGL loaded in 1.54 s and processed 47 no-hand frames in the next 3 s. Synthetic two-hand gate alone averaged ~10 µs/update over 100k iterations on Node 24.22.3. Existing effect-covered docs/media/demo.mp4 yielded no activations in a local playback experiment (311 samples, 25 with hands). It shows other moves and is unsuitable for accuracy estimates. Physical testing remains essential.

- Playable client. Production build and 2 Chromium Playwright tests passed (44.6 s total). Independent 1440×900 and 390×844 contexts used dev-only sign keys over real WebSockets, traded four hits, refreshed and resumed, agreed on Zora winning 66–0 and rematched at 100–100. Separate fake-device test denied then granted access, loaded the worker and checked video only. Reviewed home, setup, lobby, fight and results captures. Fixed narrow-screen composition, camera cleanup on closed rooms and build proxy support.

- Release candidate. Added palm-scale calibration, shared one-hand fallback in practice, a standalone duel demo, celebration effects, clearer attack titles and camera feedback. Clean web-only install, model checksum, production build and 18 Node tests (10 vision and 8 multiplayer) passed. npm audit --omit=dev reported zero known vulnerabilities. The build emits non-fatal Lucide “use client” directive warnings.
- Five Playwright checks passed on Chromium 156 with two independent browser contexts. Production denied then granted fake camera access, loaded the real model, ignored dev mode and released the stream on exit. Dev tests covered a complete four-round match, resume, scorecard export, rematch, settings, practice, invalid-room cleanup and a second duel driven by synthetic landmarks in both workers through a Six Seven KO. The latter replaces detector output, preserving temporal gates, client logic and server. No physical-camera claim.
- Rechecked Python after integration (162 passed, compilation and Ruff passed). The production process served HTML, application/wasm and a 100 HP WebSocket room on port 3000. A Cloud preview is owner-only. No public deployment or continuation task.

## 1v1 follow-up

- Decoupled Six Seven from the front-facing static palm test. Added a repeatable drill, animated palm-up cue and three-stage progress feedback. Build, 20 Node tests and two targeted Playwright tests passed, including a synthetic cupped-palm knockout. Physical verification pending.
