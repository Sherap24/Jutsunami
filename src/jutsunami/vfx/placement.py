"""Pure clone layout: place clones beside the live person, inside the frame, without covering them."""

from __future__ import annotations

from dataclasses import dataclass

from .config import VfxConfig


@dataclass(frozen=True)
class ClonePlacement:
    x: int  # top-left of the scaled cutout in frame coordinates
    y: int
    width: int
    height: int
    scale: float
    side: str  # "left" or "right"


@dataclass(frozen=True)
class PlacementPlan:
    placements: tuple[ClonePlacement, ...]
    requested: int
    notes: tuple[str, ...] = ()


def plan_clone_placements(
    cutout_size: tuple[int, int],
    person_bbox: tuple[float, float, float, float],
    frame_size: tuple[int, int],
    config: VfxConfig,
    bottom_clipped: bool,
) -> PlacementPlan:
    """Choose clone slots left/right of the person.

    Scales clones down (never below clone_min_scale) until they fit; first tries strict
    non-overlap, then allows a small overlap (clone tucks behind the person). If only one side
    fits, returns one clone and says so. If none fit, returns an empty plan with a note.
    A bottom-clipped cutout is anchored to the frame bottom so no cut edge shows.
    """
    cw, ch = cutout_size
    width, height = frame_size
    sx0, sy0, sx1, sy1 = person_bbox
    margin = 0.01 * width
    gap = config.clone_gap_frac * width
    bottom = float(height) if bottom_clipped else min(float(height), max(sy1, 0.0))
    scales = []
    s = config.clone_scale
    while s >= config.clone_min_scale - 1e-9:
        scales.append(round(s, 4))
        s -= 0.04

    best: tuple[int, float, list[ClonePlacement]] = (0, 0.0, [])
    for overlap_frac in (0.0, config.clone_max_overlap):
        for scale in scales:
            w, h = cw * scale, ch * scale
            if bottom - h < 0:  # would leave the top of the frame
                continue
            ov = overlap_frac * w
            found: list[ClonePlacement] = []
            left_x = sx0 - gap - w + ov
            if left_x >= margin:
                found.append(ClonePlacement(int(round(left_x)), int(round(bottom - h)),
                                            int(round(w)), int(round(h)), scale, "left"))
            right_x = sx1 + gap - ov
            if right_x + w <= width - margin:
                found.append(ClonePlacement(int(round(right_x)), int(round(bottom - h)),
                                            int(round(w)), int(round(h)), scale, "right"))
            if len(found) >= config.clone_count:
                return PlacementPlan(tuple(found[: config.clone_count]), config.clone_count)
            if (len(found), scale) > (best[0], best[1]):
                best = (len(found), scale, found)
    if best[0] >= 1:
        note = f"insufficient space: placed {best[0]} of {config.clone_count} clones"
        return PlacementPlan(tuple(best[2]), config.clone_count, (note,))
    return PlacementPlan((), config.clone_count, ("insufficient space for any clone",))
