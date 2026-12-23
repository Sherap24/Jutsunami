# Sprint checkpoints

- Audited main e0d4b55, both unmerged branches and existing assets. Created codex/jutsunami-online-v1. Python 3.12.14, MediaPipe 0.10.21, pytest 9.2.0: 162 passed. Compilation and Ruff 0.16.10 passed. Includes blank-frame tracking, no physical webcam. Bootstrapped pinned local model download and browser package.

- Server checkpoint. TypeScript passed and all eight server tests passed, including simultaneous finish, replay, reconnect, rematch and real socket transport.

- Vision checkpoint. 17/17 Node tests passed (9 synthetic vision cases) and strict TS passed. Isolated production worker smoke in headless Chromium with fake camera and software WebGL loaded in 1.54 s and processed 47 no-hand frames in the next 3 s. Synthetic two-hand gate alone averaged ~10 µs/update over 100k iterations on Node 24.22.3. Existing effect-covered docs/media/demo.mp4 yielded no activations in a local playback experiment (311 samples, 25 with hands). It shows other moves and is unsuitable for accuracy estimates. Physical testing remains essential.
