# Sprint checkpoints

- Audited main e0d4b55, both unmerged branches and existing assets. Created codex/jutsunami-online-v1. Python 3.12.14, MediaPipe 0.10.21, pytest 9.2.0: 162 passed. Compilation and Ruff 0.16.10 passed. Includes blank-frame tracking, no physical webcam. Bootstrapped pinned local model download and browser package.

- Server checkpoint. TypeScript passed and all eight server tests passed, including simultaneous finish, replay, reconnect, rematch and real socket transport.

- Vision checkpoint. 17/17 Node tests passed (9 synthetic vision cases) and strict TS passed. Isolated production worker smoke in headless Chromium with fake camera and software WebGL loaded in 1.54 s and processed 47 no-hand frames in the next 3 s. Synthetic two-hand gate alone averaged ~10 µs/update over 100k iterations on Node 24.22.3. Existing effect-covered docs/media/demo.mp4 yielded no activations in a local playback experiment (311 samples, 25 with hands). It shows other moves and is unsuitable for accuracy estimates. Physical testing remains essential.

- Playable client. Production build and 2 Chromium Playwright tests passed (44.6 s total). Independent 1440×900 and 390×844 contexts used dev-only sign keys over real WebSockets, traded four hits, refreshed and resumed, agreed on Zora winning 66–0 and rematched at 100–100. Separate fake-device test denied then granted access, loaded the worker and checked video only. Reviewed home, setup, lobby, fight and results captures. Fixed narrow-screen composition, camera cleanup on closed rooms and build proxy support.
