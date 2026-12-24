# Next session

Resume Sherap24/Jutsunami on `codex/jutsunami-online-v1`. Check git status and the remote branch before editing. Read AGENTS.md and [sprint results](SPRINT_PROGRESS.md). Do not use resets, paid continuations, parallel writers, force push or merge. The owner authorized a public link without login for this playtest. Keep DNS, billing and the existing audience unchanged. No continuation was scheduled.

## Main orchestrator

Route requests through the main conversation. Follow the [project roles](AGENTS.md#jutsunami-online-orchestration) and use the specialists on demand. The current priority is a reliable, funny 1v1 game. The player reported improved Six Seven recognition and smooth FPS after d6f4468. Preserve that experience and distinguish this feedback from controlled device measurements.

## Current state

The browser slice lives under web/. Python, root launcher and existing demos are untouched. The public [playtest](web/PLAYTEST.md) uses a Worker and D1. All inference remains on device. The worker and model files are prepared from locked npm dependencies and two checksum-pinned model downloads, excluded from Git. Node 24 is recommended.

- Fresh checkout: `cd web`, `npm ci`, `npm run dev`. Use [the playtest and hosting guide](web/README.md).
- Verify: `npm test`, `npm run e2e` (includes type check and production build). Chromium is required. In the original Cloud workspace set npm_config_cache=/workspace/scratch/npm if the default cache is unwritable. The Python venv is /workspace/pyenv.
- Trace sign feedback through src/vision/evidence.ts → swap.ts → gate.ts → worker.ts → src/main.tsx. The server uses shared.ts, server/rooms.ts and server/socket.ts. Only a session token from the current tab can restore a seat. Room state dies on process restart in the Node edition. See web/src/http.ts and web/server/edge.ts for the Sites edition. See [architecture](ARCHITECTURE.md).

The game is still 1v1. The fox and tiger now have three original movie and TV parody attacks in addition to Six Seven and Aura Overload. Watch demo previews each attack without a camera. See web/src/Cutaways.tsx and web/src/cutaways.css. Synchronized 2v2 is deferred.

## Current release

Sites v3 (ff88e97 in the separate Sites repository) lowers Six Seven travel and guards against exaggerated one-arm waves. Verify future releases against the hosted URL with web/scripts/duel-smoke.mjs. Confirm that the public client still uses the intended worker asset. Keep the tracked D1 journal and migration with the release.

## First follow-up

1. Read [the detector comparison](web/SIX_SEVEN.md). Retest the reported palm-up misses using Practice → Six Seven. Run two physical webcams under good and poor lighting. Pay particular attention to curled-finger rejection, partial occlusion, two-hand dropout and whether players can follow the Six Seven swap hint. A one-hand alternate is available. Keep imagery local.
2. Try iOS Safari and Android Chrome, then simulate high RTT, a sleeping browser, and network recovery. First valid server arrival wins. Late packets never reopen a resolved turn. A modified client can forge individual signs.
3. Gather consented, session-separated measurements before tuning recognition. Compare time to first hit, false triggers, voluntary rematches and difficulty. Check which jokes land on mute and during rematches. The current build has no telemetry. Validate quotas and network latency in staging before promoting the public link widely. The Sites release uses HTTPS polling. Only the Node edition needs WSS.
