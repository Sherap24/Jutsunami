# Architecture and audit

**Python baseline e0d4b55.** OpenCV mirrors frames. MediaPipe Holistic supplies hand and pose observations. Geometry and body-relative rules score Shadow Clone (two finger signs), Unlimited Void (raised index), Gear Second (low fists), Kamehameha (side charge then central release within 3 s), Rasengan and Chidori (isolated open hand up/down). TemporalGate uses 0.72 evidence, 0.08 margin, six stable frames, 2 s per move and 0.6 s global cooldown. The four entries in config/moves.json are descriptive and stale. No Python runtime changes.

EffectManager consumes activation events, maintains a frame buffer, composites procedural effects and replicates attacks on segmented clones. Python CI uses pytest, compileall and Ruff. Synthetic VFX benchmarks exclude detection and display. The README reports ~6 FPS for one owner's demo. docs/media has that video and GIFs, docs/assets has synthetic previews. Neither validates the web implementation. Unmerged codex/m1-responsiveness and codex/m2-five-moves explore separate hands/pose tracking and fewer live rules. Leave both intact.

**Browser design.** Separate web/ package. React and Vite render the client. Local MediaPipe Tasks Vision in a worker feeds geometric evidence and temporal decisions. Node and ws serve one in-memory authority. Only aliases, room/session controls, time sync and discrete sign events cross the socket. No camera frames, recordings, landmarks or microphone. Never trust client-reported damage, clocks or winners. A modified client can still forge individual signs. Use with friends.

## Room contract

A six-character random invitation selects one of up to 1,000 ephemeral two-seat rooms. The invite grants the second seat. Only a private random token returned to its owner can recover a seat. Clients use sessionStorage. The socket checks origin host, payload size, rate and heartbeat. Restarting the process drops all rooms.

Both ready votes issue a new turn with a server deadline. The server accepts only the next index, turn and sign during battle. Six Seven also accepts peace, fist, peace. One synchronous transition to attack closes the race and deducts 34 or 50 HP (clamped). Server arrival order breaks ties. RTT can affect fairness. After 2.5 s, show results or start another countdown. Both votes reset the match. A disconnect gives 45 s to resume, replaying interrupted combos with a new turn, retaining committed hits. Leave or 30 min idle closes the room.

## Attack selection

The room chooses a random starting index into the list of comedy attacks. Rounds one and two take consecutive entries. A rematch advances the starting index by two, so the unused third gag opens the next duel. Resuming a turn keeps the assigned attack. From round three onward, Six Seven and Aura Overload alternate. The server sends the attack name and actual damage to both players. Each browser renders its own 2.5-second effect and synthesized audio. Skipping motion or muting sound has no effect on hit resolution.

## Local perception

Mirrored preview, unmirrored inference. Only one frame in flight at up to 20 Hz. A dedicated worker runs the MediaPipe hand landmarker on up to two hands. Finger extension combines scale-normalized reach with straightness. Sign fit needs 0.72 and a 0.08 margin. Unknown, clipped and ambiguous hands break holds. Require 200 ms and three samples, then 240 ms global and 900 ms per-sign cooldowns. Six Seven sorts hands spatially and requires two opposed swaps with stable extrema 100–1600 ms apart. This is rule evidence, never a probability.

The first stable palm calibrates vertical separation to 1.05 times the wrist-to-middle-knuckle distance, bounded at 8–11% of image height. Six Seven uses three or more unfolded fingers per hand in local 3D, independent of the stricter one-hand palm pose. Hand positions come from wrist and knuckle centers in image space. Both must move oppositely by at least 72% of the calibrated separation. A short loss of tracking can preserve a confirmed stage for 180 ms without advancing it. A closed hand or crossing the minimum separation resets motion. No calibration data leaves the worker.
