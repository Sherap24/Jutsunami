"""Person segmentation adapters, mask quality gating, and cutout extraction."""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np

from .config import VfxConfig


class SegmenterUnavailable(RuntimeError):
    pass


class PersonSegmenter(Protocol):
    def segment(self, frame_bgr: np.ndarray) -> np.ndarray:
        """Return a float person-probability mask in [0, 1] (HxW or any size)."""

    def close(self) -> None: ...


class MediaPipeSelfieSegmenter:
    """MediaPipe legacy Selfie Segmentation (model bundled in the wheel; no download).

    NOT exercised in the development sandbox (MediaPipe unavailable there).
    """

    def __init__(self, model_selection: int = 0) -> None:
        try:
            import mediapipe as mp

            self._model = mp.solutions.selfie_segmentation.SelfieSegmentation(
                model_selection=model_selection
            )
        except Exception as exc:  # ImportError, AttributeError, RuntimeError
            raise SegmenterUnavailable(f"MediaPipe selfie segmentation unavailable: {exc}") from exc

    def segment(self, frame_bgr: np.ndarray) -> np.ndarray:
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        rgb.flags.writeable = False
        result = self._model.process(rgb)
        if result.segmentation_mask is None:
            raise RuntimeError("segmenter returned no mask")
        return np.asarray(result.segmentation_mask, dtype=np.float32)

    def close(self) -> None:
        self._model.close()


@dataclass(frozen=True)
class Cutout:
    bgr: np.ndarray  # uint8 hxwx3 crop of real captured pixels
    alpha: np.ndarray  # float32 hxw in [0, 1], feathered
    bbox: tuple[int, int, int, int]  # x0, y0, x1, y1 in the source frame
    frame_size: tuple[int, int]  # (width, height) of the source frame
    area_fraction: float
    confidence: float
    touches_bottom: bool
    touches_sides: bool


@dataclass(frozen=True)
class CutoutFailure:
    reason: str


def extract_cutout(frame_bgr: np.ndarray, mask: np.ndarray | None, config: VfxConfig
                   ) -> Cutout | CutoutFailure:
    """Quality-gate a person mask and cut the person (real pixels) out of the frame."""
    if frame_bgr is None or frame_bgr.ndim != 3 or frame_bgr.size == 0:
        return CutoutFailure("invalid frame")
    if mask is None or np.ndim(mask) != 2 or np.size(mask) == 0:
        return CutoutFailure("invalid or missing mask")
    height, width = frame_bgr.shape[:2]
    m = np.nan_to_num(np.asarray(mask, dtype=np.float32), nan=0.0)
    if m.shape != (height, width):  # variable camera resolution: resample the mask
        m = cv2.resize(m, (width, height), interpolation=cv2.INTER_LINEAR)
    m = np.clip(m, 0.0, 1.0)

    binary = (m > 0.5).astype(np.uint8)
    area = float(binary.mean())
    if area < config.min_mask_area:
        return CutoutFailure(f"no person found (mask covers {area:.1%} of the frame)")
    if area > config.max_mask_area:
        return CutoutFailure(f"mask covers {area:.0%} of the frame (background leak)")
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE,
                              cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    if count < 2:
        return CutoutFailure("no person region after cleanup")
    best = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    keep = labels == best
    ys, xs = np.where(keep)
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    pad = 2
    x0, y0 = max(x0 - pad, 0), max(y0 - pad, 0)
    x1, y1 = min(x1 + pad, width), min(y1 + pad, height)
    if (x1 - x0) < 24 or (y1 - y0) < 24:
        return CutoutFailure("person region too small")
    region = m[y0:y1, x0:x1]
    confidence = float(np.mean(np.abs(region - 0.5) * 2.0))
    if confidence < config.min_mask_confidence:
        minimum = config.min_mask_confidence
        return CutoutFailure(f"low-confidence mask ({confidence:.2f} < {minimum})")

    keep_soft = cv2.GaussianBlur(
        cv2.dilate(keep.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(np.float32),
        (0, 0), 1.2,
    )
    alpha = np.clip(np.clip((m - 0.35) / 0.3, 0.0, 1.0) * keep_soft, 0.0, 1.0)
    return Cutout(
        np.ascontiguousarray(frame_bgr[y0:y1, x0:x1]),
        np.ascontiguousarray(alpha[y0:y1, x0:x1].astype(np.float32)),
        (x0, y0, x1, y1), (width, height), area, confidence,
        touches_bottom=y1 >= height - 1, touches_sides=x0 <= 0 or x1 >= width,
    )


class InlineExecutor:
    """Synchronous executor with the Future interface (deterministic tests, headless demos)."""

    def submit(self, fn: Callable, *args, **kwargs) -> Future:
        future: Future = Future()
        try:
            future.set_result(fn(*args, **kwargs))
        except Exception as exc:  # noqa: BLE001 - surfaced via the future
            future.set_exception(exc)
        return future

    def shutdown(self, wait: bool = True, **_: object) -> None:
        pass


class SegmentationService:
    """Runs segmentation off the camera loop; the segmenter is created lazily in the worker."""

    def __init__(self, config: VfxConfig,
                 factory: Callable[[], PersonSegmenter] | None = MediaPipeSelfieSegmenter,
                 executor: object | None = None) -> None:
        self.config = config
        self._factory = factory
        self._segmenter: PersonSegmenter | None = None
        self._executor = executor or ThreadPoolExecutor(1, thread_name_prefix="jutsunami-seg")

    def submit(self, frame_bgr: np.ndarray) -> Future:
        return self._executor.submit(self._run, frame_bgr)

    def _run(self, frame_bgr: np.ndarray) -> Cutout | CutoutFailure:
        if self._factory is None:
            return CutoutFailure("segmentation disabled")
        try:
            if self._segmenter is None:
                self._segmenter = self._factory()
            mask = self._segmenter.segment(frame_bgr)
        except SegmenterUnavailable as exc:
            return CutoutFailure(str(exc))
        except Exception as exc:  # noqa: BLE001 - never crash the app for a failed effect
            return CutoutFailure(f"segmentation error: {exc}")
        return extract_cutout(frame_bgr, mask, self.config)

    def submit_mask(self, frame_bgr: np.ndarray) -> Future:
        """Raw person mask for one frame (live clones); never raises through the future."""
        return self._executor.submit(self._run_mask, frame_bgr)

    def _run_mask(self, frame_bgr: np.ndarray) -> np.ndarray | None:
        if self._factory is None:
            return None
        try:
            if self._segmenter is None:
                self._segmenter = self._factory()
            mask = np.asarray(self._segmenter.segment(frame_bgr), dtype=np.float32)
        except Exception:  # noqa: BLE001 - a missing live frame just keeps the snapshot clone
            return None
        h, w = frame_bgr.shape[:2]
        if mask.ndim != 2 or mask.size == 0:
            return None
        if mask.shape != (h, w):
            mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR)
        return np.clip(np.nan_to_num(mask), 0.0, 1.0)

    def close(self) -> None:
        segmenter = self._segmenter
        if segmenter is not None:
            with contextlib.suppress(Exception):
                self._executor.submit(segmenter.close).result(timeout=2.0)
        self._executor.shutdown(wait=False)


@dataclass(frozen=True)
class LiveFrame:
    """A clean camera frame, its person mask, and the landmarks seen in that frame."""

    t: float
    frame: np.ndarray
    mask: np.ndarray
    observation: object | None
    serial: int


class LiveFeed:
    """Keeps at most one segmentation request in flight and exposes the newest finished one.

    Effects call ``want`` while they need live frames; nothing is segmented otherwise, so the
    per-frame cost is paid only while live clones are on screen.
    """

    def __init__(self, service: SegmentationService | None) -> None:
        self.service = service
        self.latest: LiveFrame | None = None
        self._pending: tuple[Future, float, np.ndarray, object | None] | None = None
        self._wanted_until = -1e9
        self._serial = 0

    def want(self, now: float, for_s: float = 0.3) -> None:
        self._wanted_until = max(self._wanted_until, now + for_s)

    def wanted(self, now: float) -> bool:
        return self.service is not None and now <= self._wanted_until

    def offer(self, frame: np.ndarray, observation: object | None, now: float) -> None:
        """Collect a finished request, then submit this frame if the worker is idle."""
        self.poll()
        if self._pending is None and self.wanted(now):
            copy = frame.copy()
            assert self.service is not None
            self._pending = (self.service.submit_mask(copy), now, copy, observation)

    def poll(self) -> None:
        if self._pending is None or not self._pending[0].done():
            return
        future, t, frame, observation = self._pending
        self._pending = None
        try:
            mask = future.result()
        except Exception:  # noqa: BLE001
            mask = None
        if mask is not None:
            self._serial += 1
            self.latest = LiveFrame(t, frame, mask, observation, self._serial)

    def reset(self) -> None:
        self.latest = None
        self._pending = None
        self._wanted_until = -1e9
