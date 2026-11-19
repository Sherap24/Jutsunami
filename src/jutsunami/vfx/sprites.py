"""Transparent sprite-sheet playback (frame-time based), caching, and procedural smoke sprites."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np


class AssetLoadError(RuntimeError):
    """A sprite asset could not be read or is malformed."""


@dataclass(frozen=True)
class SpriteFrame:
    bgr: np.ndarray  # uint8 HxWx3
    alpha: np.ndarray  # float32 HxW in [0, 1]


@dataclass(frozen=True)
class SpriteSheet:
    frames: tuple[SpriteFrame, ...]
    fps: float = 24.0
    loop: bool = False
    additive: bool = False
    pivot: tuple[float, float] = (0.5, 0.5)

    @property
    def duration_s(self) -> float:
        return len(self.frames) / self.fps

    def frame_index(self, age_s: float) -> int:
        index = int(max(age_s, 0.0) * self.fps)
        n = len(self.frames)
        return index % n if self.loop else min(index, n - 1)

    def frame_at(self, age_s: float) -> SpriteFrame:
        return self.frames[self.frame_index(age_s)]

    def finished(self, age_s: float) -> bool:
        return not self.loop and age_s >= self.duration_s


def load_sprite_sheet(
    png_path: str | Path, cols: int, rows: int, frame_count: int | None = None,
    fps: float = 24.0, loop: bool = False, additive: bool = False,
    pivot: tuple[float, float] = (0.5, 0.5),
) -> SpriteSheet:
    """Slice a grid atlas (row-major, straight alpha) into frames. Raises AssetLoadError."""
    path = Path(png_path)
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED) if path.is_file() else None
    if image is None:
        raise AssetLoadError(f"cannot read sprite sheet: {path}")
    if cols < 1 or rows < 1 or fps <= 0:
        raise AssetLoadError("cols, rows and fps must be positive")
    count = frame_count if frame_count is not None else cols * rows
    if not 1 <= count <= cols * rows:
        raise AssetLoadError(f"frame_count {count} does not fit a {cols}x{rows} grid")
    h, w = image.shape[:2]
    if w % cols or h % rows:
        raise AssetLoadError(f"image {w}x{h} is not divisible into {cols}x{rows} cells")
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 3:
        if not additive:
            raise AssetLoadError("opaque 3-channel sheets are only accepted as additive")
        alpha_plane = image.max(axis=2).astype(np.float32) / 255.0
        image = np.dstack([image, (alpha_plane * 255).astype(np.uint8)])
    cw, ch = w // cols, h // rows
    frames = []
    for index in range(count):
        r, c = divmod(index, cols)
        cell = image[r * ch : (r + 1) * ch, c * cw : (c + 1) * cw]
        frames.append(SpriteFrame(np.ascontiguousarray(cell[:, :, :3]),
                                  cell[:, :, 3].astype(np.float32) / 255.0))
    return SpriteSheet(tuple(frames), float(fps), loop, additive, pivot)


def load_sprite_sheet_with_sidecar(png_path: str | Path, sidecar_path: str | Path) -> SpriteSheet:
    """Jutsunami sidecar schema: {cols, rows, frame_count?, fps?, loop?, blend?, pivot?}.

    This is our own flipbook-style schema; it was NOT validated against third-party sidecars.
    """
    try:
        data = json.loads(Path(sidecar_path).read_text(encoding="utf-8"))
        return load_sprite_sheet(
            png_path, int(data["cols"]), int(data["rows"]), data.get("frame_count"),
            float(data.get("fps", 24.0)), bool(data.get("loop", False)),
            data.get("blend", "alpha") == "additive", tuple(data.get("pivot", (0.5, 0.5))),
        )
    except AssetLoadError:
        raise
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise AssetLoadError(f"invalid sprite sidecar {sidecar_path}: {exc}") from exc


class SpriteCache:
    """Decode each sheet once; failures are remembered so they are not retried every frame."""

    def __init__(self) -> None:
        self._sheets: dict[object, SpriteSheet | None] = {}
        self.errors: dict[object, str] = {}

    def get(self, key: object, loader: Callable[[], SpriteSheet]) -> SpriteSheet | None:
        if key not in self._sheets:
            try:
                self._sheets[key] = loader()
            except AssetLoadError as exc:
                self._sheets[key] = None
                self.errors[key] = str(exc)
        return self._sheets[key]


@lru_cache(maxsize=4)
def procedural_smoke_sheet(size: int = 64, frames: int = 12, seed: int = 3) -> SpriteSheet:
    """Original procedural smoke puff animation (soft alpha, churning noise); no external assets."""
    rng = np.random.default_rng(seed)
    noise = np.zeros((size, size), np.float32)
    for octave, weight in ((4, 0.55), (8, 0.3), (16, 0.15)):
        layer = rng.random((octave, octave)).astype(np.float32)
        noise += weight * cv2.resize(layer, (size, size), interpolation=cv2.INTER_CUBIC)
    noise = (noise - noise.min()) / max(float(np.ptp(noise)), 1e-6)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    dist = np.hypot(xx - size / 2, yy - size / 2) / (size / 2)
    out = []
    for k in range(frames):
        g = k / max(frames - 1, 1)
        churn = np.roll(noise, (k * 3, k * 2), axis=(0, 1))
        radius = 0.45 + 0.5 * g
        radial = np.clip((radius - dist) / 0.35, 0.0, 1.0)
        alpha = np.clip(churn * 2.1 - 0.3, 0.0, 1.0) * radial * (1.0 - 0.5 * g)
        shade = (0.78 + 0.22 * churn)[:, :, None] * np.array([240, 236, 232], np.float32)
        out.append(SpriteFrame(np.clip(shade, 0, 255).astype(np.uint8), alpha.astype(np.float32)))
    return SpriteSheet(tuple(out), fps=frames / 1.0, loop=False)
