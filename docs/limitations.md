# Limitations and failure analysis

## Unverified behavior

The application has not processed a physical webcam frame in this environment. MediaPipe model
initialization is verified; camera acquisition, landmark quality, HUD responsiveness, and effects
on actual footage are not. Synthetic fixtures cannot represent detector noise or anatomy.

## Recognition limitations

- The rules encode one reproducible interpretation of each inspired gesture, not every fan's
  performance style or a canonical semantic definition.
- Two-hand self-occlusion is likely for Shadow Clone and Kamehameha poses. Holistic may drop a hand.
- A pointing gesture near the face may resemble Unlimited Void; the hold threshold reduces but does
  not eliminate false activation.
- Gear Second is the least visually specific class and can overlap with ordinary two-fist stances.
- Apparent 2D arm extension cannot reliably distinguish motion toward the camera. Pose angles and
  ordered lateral-to-central movement are proxies.
- Mirroring can affect handedness labels, though current rules intentionally avoid left/right
  identity. Future asymmetric moves must normalize it explicitly.
- Fixed thresholds have not been calibrated across skin tones, lighting, camera fields of view,
  limb proportions, mobility differences, or seated use.

## Engineering limitations

- MediaPipe Holistic is convenient but the legacy Solutions API may eventually be superseded by
  Tasks. The adapter boundary limits migration cost.
- The app recognizes one person and does not associate hands across multiple people.
- Event JSONL is append-only and has no log rotation.
- Ruff was unavailable in the restricted environment; tests and byte-compilation ran instead.
- There is no prerecorded fixture video because fabricating or downloading unlicensed footage
  would weaken provenance. Landmark-only capture is provided.

## Highest-value next steps

1. Collect multi-session negative-heavy recordings and measure false activations before adding moves.
2. Plot component distributions and calibrate thresholds/margins on development sessions.
3. Add landmark dropout tolerance and explicit motion trajectories for Kamehameha.
4. Compare the heuristic baseline with a small random forest, then a temporal model only if justified.
5. Run the included Python 3.11/3.12 CI workflow in a connected Git hosting environment.

