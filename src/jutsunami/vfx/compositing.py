"""Alpha/additive compositing primitives with ROI clipping (all coordinates in pixels)."""

from __future__ import annotations

import cv2
import numpy as np


def clip_roi(x: int, y: int, w: int, h: int, width: int, height: int):
    """Intersect a w*h patch placed at (x, y) with the frame.

    Returns (src_x0, src_y0, dst_x0, dst_y0, cw, ch) or None when fully outside.
    """
    dx0, dy0 = max(x, 0), max(y, 0)
    dx1, dy1 = min(x + w, width), min(y + h, height)
    if dx1 <= dx0 or dy1 <= dy0:
        return None
    return dx0 - x, dy0 - y, dx0, dy0, dx1 - dx0, dy1 - dy0


def blend_alpha(
    dst: np.ndarray, src_bgr: np.ndarray, alpha: np.ndarray, x: int, y: int, opacity: float = 1.0
) -> bool:
    """Straight-alpha composite of src onto dst in place. Returns False if nothing was drawn."""
    h, w = alpha.shape[:2]
    roi = clip_roi(x, y, w, h, dst.shape[1], dst.shape[0])
    if roi is None or opacity <= 0.0:
        return False
    sx, sy, dx, dy, cw, ch = roi
    a = alpha[sy : sy + ch, sx : sx + cw, None].astype(np.float32) * float(opacity)
    src = src_bgr[sy : sy + ch, sx : sx + cw].astype(np.float32)
    out = dst[dy : dy + ch, dx : dx + cw]
    out[:] = (out.astype(np.float32) * (1.0 - a) + src * a + 0.5).astype(np.uint8)
    return True


class PreparedSprite:
    """BGR+alpha split into a solid interior (fast masked uint8 path) and a feathered edge band."""

    def __init__(self, bgr: np.ndarray, alpha: np.ndarray, solid: float = 0.995,
                 floor: float = 0.004) -> None:
        self.bgr = np.ascontiguousarray(bgr)
        self.alpha = alpha
        self.h, self.w = alpha.shape[:2]
        self.interior = np.ascontiguousarray((alpha >= solid).astype(np.uint8) * 255)
        edge = (alpha > floor) & (alpha < solid)
        self.ey, self.ex = np.nonzero(edge)
        self.ea = alpha[edge].astype(np.float32)[:, None]
        self.ec = bgr[edge].astype(np.float32)


def blend_prepared(dst: np.ndarray, sp: PreparedSprite, x: int, y: int,
                   opacity: float = 1.0) -> bool:
    """Equivalent to blend_alpha (within ~1 level) but several times faster for large sprites."""
    roi = clip_roi(x, y, sp.w, sp.h, dst.shape[1], dst.shape[0])
    if roi is None or opacity <= 0.0:
        return False
    sx, sy, dx, dy, cw, ch = roi
    region = dst[dy : dy + ch, dx : dx + cw]
    src = sp.bgr[sy : sy + ch, sx : sx + cw]
    ey, ex, ea, ec = sp.ey, sp.ex, sp.ea, sp.ec
    if (sx, sy, cw, ch) != (0, 0, sp.w, sp.h):
        keep = (ey >= sy) & (ey < sy + ch) & (ex >= sx) & (ex < sx + cw)
        ey, ex, ea, ec = ey[keep], ex[keep], ea[keep], ec[keep]
    ey, ex = ey - sy, ex - sx
    if ey.size:
        a = ea * float(opacity)
        edge_px = np.clip(region[ey, ex].astype(np.float32) * (1.0 - a) + ec * a + 0.5, 0, 255
                          ).astype(np.uint8)
    blended = cv2.addWeighted(region, 1.0 - float(opacity), src, float(opacity), 0.0)
    mask = sp.interior[sy : sy + ch, sx : sx + cw]
    cv2.copyTo(blended, mask, region)  # masked uint8 copy writes through the ROI view
    if ey.size:
        region[ey, ex] = edge_px
    return True


def blend_additive(dst: np.ndarray, src_bgr: np.ndarray, x: int, y: int, gain: float = 1.0) -> bool:
    """Saturating additive composite (glow/energy)."""
    h, w = src_bgr.shape[:2]
    roi = clip_roi(x, y, w, h, dst.shape[1], dst.shape[0])
    if roi is None or gain <= 0.0:
        return False
    sx, sy, dx, dy, cw, ch = roi
    patch = src_bgr[sy : sy + ch, sx : sx + cw]
    if gain != 1.0:
        patch = cv2.convertScaleAbs(patch, alpha=gain)
    out = dst[dy : dy + ch, dx : dx + cw]
    cv2.add(out, patch, dst=out)
    return True


def scale_cutout(bgr: np.ndarray, alpha: np.ndarray, factor: float):
    """Resize a BGR+alpha pair by factor (area filter when shrinking)."""
    h, w = alpha.shape[:2]
    nw, nh = max(1, int(round(w * factor))), max(1, int(round(h * factor)))
    if (nw, nh) == (w, h):
        return bgr, alpha
    interp = cv2.INTER_AREA if factor < 1.0 else cv2.INTER_LINEAR
    return (
        cv2.resize(bgr, (nw, nh), interpolation=interp),
        cv2.resize(alpha, (nw, nh), interpolation=cv2.INTER_LINEAR),
    )


def protect_alpha(
    alpha: np.ndarray, origin: tuple[int, int], bbox: tuple[float, float, float, float],
    feather_px: float = 10.0,
) -> np.ndarray:
    """Return alpha with a feathered hole where bbox (frame coords) overlaps the patch.

    Keeps the live person unobstructed. Returns the input unchanged when there is no overlap.
    """
    h, w = alpha.shape[:2]
    ox, oy = origin
    x0, y0, x1, y1 = (bbox[0] - ox, bbox[1] - oy, bbox[2] - ox, bbox[3] - oy)
    if x1 <= 0 or y1 <= 0 or x0 >= w or y0 >= h:
        return alpha
    keep = np.ones((h, w), np.float32)
    keep[max(int(y0), 0) : min(int(y1), h), max(int(x0), 0) : min(int(x1), w)] = 0.0
    if feather_px > 0.5:
        keep = cv2.GaussianBlur(keep, (0, 0), feather_px * 0.5)
    return alpha * keep


def multiply_map(dst: np.ndarray, factor_u8: np.ndarray) -> None:
    """Multiply dst in place by a uint8 map (255 = unchanged), 1 or 3 channels, resized to dst."""
    h, w = dst.shape[:2]
    if factor_u8.shape[:2] != (h, w):
        factor_u8 = cv2.resize(factor_u8, (w, h), interpolation=cv2.INTER_LINEAR)
    map3 = factor_u8 if factor_u8.ndim == 3 else cv2.merge([factor_u8, factor_u8, factor_u8])
    cv2.multiply(dst, map3, dst=dst, scale=1.0 / 255.0)


def ease_out(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float, overshoot: float = 1.4) -> float:
    t = min(max(t, 0.0), 1.0)
    c3 = overshoot + 1.0
    return 1.0 + c3 * (t - 1.0) ** 3 + overshoot * (t - 1.0) ** 2


def envelope(age: float, fade_in: float, total: float, fade_out: float) -> float:
    """0->1 over fade_in, hold, 1->0 over the last fade_out seconds of total."""
    if age < 0 or age >= total:
        return 0.0
    up = 1.0 if fade_in <= 0 else min(age / fade_in, 1.0)
    down = 1.0 if fade_out <= 0 else min((total - age) / fade_out, 1.0)
    return float(min(up, down))


class GlowCanvas:
    """Low-resolution additive scratch layer over a frame ROI; blur + upscale + add on composite."""

    MAX_PX = 360  # bounds blur/resize cost regardless of frame resolution

    def __init__(self, roi: tuple[int, int, int, int], scale: float) -> None:
        x0, y0, x1, y1 = roi
        self.x0, self.y0 = int(x0), int(y0)
        self.w, self.h = max(1, int(x1 - x0)), max(1, int(y1 - y0))
        self.scale = max(0.05, min(float(scale), self.MAX_PX / max(self.w, self.h)))
        sw, sh = max(1, int(self.w * self.scale)), max(1, int(self.h * self.scale))
        self.img = np.zeros((sh, sw, 3), np.uint8)

    def _p(self, point) -> tuple[int, int]:
        return (int(round((point[0] - self.x0) * self.scale)),
                int(round((point[1] - self.y0) * self.scale)))

    def _t(self, thickness: float) -> int:
        return max(1, int(round(thickness * self.scale)))

    def line(self, a, b, color, thickness: float) -> None:
        cv2.line(self.img, self._p(a), self._p(b), color, self._t(thickness), cv2.LINE_AA)

    def polyline(self, points, color, thickness: float) -> None:
        if len(points) < 2:
            return
        pts = np.array([self._p(p) for p in points], np.int32).reshape(-1, 1, 2)
        cv2.polylines(self.img, [pts], False, color, self._t(thickness), cv2.LINE_AA)

    def circle(self, center, radius: float, color, thickness: float = -1) -> None:
        th = -1 if thickness < 0 else self._t(thickness)
        cv2.circle(self.img, self._p(center), max(1, int(round(radius * self.scale))), color, th,
                   cv2.LINE_AA)

    def ellipse(self, center, axes, color, thickness: float = -1) -> None:
        th = -1 if thickness < 0 else self._t(thickness)
        ax = (max(1, int(round(axes[0] * self.scale))), max(1, int(round(axes[1] * self.scale))))
        cv2.ellipse(self.img, self._p(center), ax, 0, 0, 360, color, th, cv2.LINE_AA)

    def composite(self, frame: np.ndarray, sigma: float = 6.0, core_gain: float = 1.0,
                  glow_gain: float = 1.0, master: float = 1.0) -> bool:
        """Add layer (+ blurred glow) into frame. master scales everything (fade envelope)."""
        if master <= 0.0 or not self.img.any():
            return False
        small = self.img
        if glow_gain > 0:
            s_c = max(0.5, sigma * self.scale)
            if s_c > 4.0:  # blur a shrunken copy: cost stays bounded for very soft glows
                f = 4.0 / s_c
                sh, sw = small.shape[:2]
                tiny = cv2.resize(small, (max(1, int(sw * f)), max(1, int(sh * f))),
                                  interpolation=cv2.INTER_AREA)
                tiny = cv2.GaussianBlur(tiny, (0, 0), 4.0)
                blurred = cv2.resize(tiny, (sw, sh), interpolation=cv2.INTER_LINEAR)
            else:
                blurred = cv2.GaussianBlur(small, (0, 0), s_c)
            small = cv2.addWeighted(small, core_gain, blurred, glow_gain, 0.0)
        elif core_gain != 1.0:
            small = cv2.convertScaleAbs(small, alpha=core_gain)
        big = cv2.resize(small, (self.w, self.h), interpolation=cv2.INTER_LINEAR)
        return blend_additive(frame, big, self.x0, self.y0, gain=master)
