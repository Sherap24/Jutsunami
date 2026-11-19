# Research review

Reviewed 2026-11-18. Source code and license pages were inspected where accessible; no external
project code was copied. The implementation adopts architectural ideas, not assets or weights.

## Primary platform references

### MediaPipe

- [Hand Landmarker documentation](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker)
  documents 21 image/world landmarks, handedness, image/video/live modes, and tracking between
  frames. [Pose Landmarker documentation](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker)
  provides body landmarks. [MediaPipe source](https://github.com/google-ai-edge/mediapipe) is
  Apache-2.0. It is mature, CPU-capable, and appropriate for a laptop baseline. Landmark loss under
  occlusion and mirrored handedness still require application-level handling.
- [Gesture Recognizer](https://developers.google.com/edge/mediapipe/solutions/vision/gesture_recognizer)
  includes an explicit `None` class and seven canned poses. That validates unknown handling as a
  first-class output, but its canned vocabulary does not represent the selected moves.

Decision: use the installed Holistic API for synchronized hands and pose behind a replaceable
adapter. Do not depend on its canned classifier.

## Reference repositories

| Reference / license | What works | Limits and legal reuse | Adaptation / contribution |
|---|---|---|---|
| [nstrande/gesture_classifier](https://github.com/nstrande/gesture_classifier), MIT | MediaPipe collection, annotation, PyTorch LSTM temporal pipeline, webcam inference | Mac/M2-oriented; requires a custom sequential dataset; README makes no reproducible accuracy claim | Retain its separation of collection/training/runtime as a future path. Jutsunami avoids an unjustified LSTM until multi-session data exists. |
| [yusif-projects/dj-hands](https://github.com/yusif-projects/dj-hands), Apache-2.0 | Rotation-invariant finger counting, local processing, overlay, pure-logic tests, configurable steadiness | Browser/TypeScript and static control gestures rather than action recognition | Adopt local/privacy-first operation, debounce-style temporal stability, and pure logic tests. |
| [Kazuhito00/NARUTO-HandSignDetection](https://github.com/Kazuhito00/NARUTO-HandSignDetection), MIT | YOLOX detects a broad Naruto sign vocabulary from images | Image detector and anime-derived/custom imagery raise dataset provenance/generalization concerns; heavier than landmarks | Use a narrow observable sign and no borrowed images/weights; measure unknown rejection. |
| [Farrellhrs/naruto-jutsu-recognition](https://github.com/Farrellhrs/naruto-jutsu-recognition), repository license not clearly surfaced during review; dataset credited CC BY 4.0 | Two-hand landmark features, random forest/CoreML, sequence-triggered effects; reports a leak-aware split | iOS-centric and dependent on a separate dataset/API workflow; reported results do not transfer to this gesture set | Useful evidence that two-hand landmark ordering and sequence logic are practical. No code/model reused because license clarity and domain mismatch. |
| [Pedro1697/jujutsu_kaisen_hands_detector](https://github.com/Pedro1697/jujutsu_kaisen_hands_detector), MIT | Custom capture pipeline and LSTM-based temporal classification | Requires collected data/weights; small-project reproducibility and participant split are unclear | Capture landmarks now; reserve an RNN baseline for sufficient session-separated data. |
| [hjeesum/DomainExpansion](https://github.com/hjeesum/DomainExpansion), no reusable license confirmed | In-browser two-hand capture, explicit `other` class, TF.js classifier | Minimum sample counts are too small for reliable generalization; random validation can leak adjacent frames | Adopt the explicit negative class concept and insist on grouped sessions. No code reused. |
| [MatinOboodi/Satoru_Gojo-Cursed-Technique](https://github.com/MatinOboodi/Satoru_Gojo-Cursed-Technique), educational/personal terms rather than a standard OSS license | Mirrored-hand compensation and two-hand particle interactions | Gesture-to-technique mapping is simple; license is not suitable for code reuse | Confirms handedness/mirroring is a real UI concern. Jutsunami rules avoid side identity where unnecessary. |
| [resowers/gesture-tracker](https://github.com/resowers/gesture-tracker), license not confirmed in review | Laptop CPU interaction, air-shape tracking, two-hand energy effect | General interaction demo, not a measured anime classifier | Supports procedural effects and CPU-first scope; no reuse. |

No convincing, permissively licensed One Piece pose-recognition repository with reproducible
evaluation was found in the searches. The Gear Second-inspired path is therefore an original,
explicit two-fist/body-pose definition rather than a borrowed classifier.

## Research methods

- Alon et al., [“A Unified Framework for Gesture Recognition and Spatiotemporal Gesture
  Segmentation”](https://doi.org/10.1109/TPAMI.2008.203), emphasizes continuous-stream temporal
  segmentation, early rejection, and preventing subgestures from matching longer gestures.
  Jutsunami applies the practical subset: winner margin, ordered stages, stability, and cooldown.
- Köpüklü et al., [“Real-time Hand Gesture Detection and Classification Using Convolutional Neural
  Networks”](https://arxiv.org/abs/1901.10323), frames the same streaming requirements: unknown
  boundaries, single activation, and compute limits. Its deep video models need datasets that this
  project does not yet have.
- Landmark LSTM/GRU/TCN/Transformer methods can learn speed and performer variability, but they are
  not automatically better with small, correlated webcam samples. Skeleton-based models are a
  future controlled comparison, not an MVP dependency.

## Candidate selection

Kamehameha has distinctive temporal structure and two-hand/body cues. Unlimited Void-inspired
index pose and the Shadow Clone-inspired two-hand pose are feasible with hand landmarks but can
conflict with ordinary pointing/peace signs, so spatial context and temporal stability are required.
Gear Second has weaker canonical hand specificity; adding two fists, separation, low position, and
bent-arm evidence makes the definition testable while honestly remaining an inspired stance.

## Measurable contribution target

The next study should compare: raw per-frame rules; rules plus stability; rules plus stability,
margin, sequence order, and cooldown. Report macro-F1, unknown recall, false activations/minute,
trigger latency, and CPU FPS on participant/session-held-out recordings. This directly measures
whether Jutsunami's rejection and temporal design improves a simpler baseline.

