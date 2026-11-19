import numpy as np
import pytest

from jutsunami.vfx.compositing import (GlowCanvas, blend_additive, blend_alpha, clip_roi,
                                       ease_out, envelope, multiply_map, protect_alpha,
                                       scale_cutout)


def test_blend_alpha_full_opacity_copies_source_exactly() -> None:
    dst = np.zeros((10, 10, 3), np.uint8)
    src = np.full((4, 4, 3), 200, np.uint8)
    assert blend_alpha(dst, src, np.ones((4, 4), np.float32), 2, 3)
    assert (dst[3:7, 2:6] == 200).all()
    assert dst.sum() == 200 * 3 * 16


def test_blend_alpha_half_opacity_mixes() -> None:
    dst = np.full((4, 4, 3), 100, np.uint8)
    src = np.full((4, 4, 3), 200, np.uint8)
    blend_alpha(dst, src, np.ones((4, 4), np.float32), 0, 0, opacity=0.5)
    assert abs(int(dst[0, 0, 0]) - 150) <= 1


def test_blend_alpha_clips_to_frame_and_ignores_outside() -> None:
    dst = np.zeros((10, 10, 3), np.uint8)
    src = np.full((6, 6, 3), 255, np.uint8)
    a = np.ones((6, 6), np.float32)
    assert blend_alpha(dst, src, a, 7, 7)  # partially outside
    assert (dst[7:, 7:] == 255).all() and dst[:7].sum() == 0
    assert blend_alpha(dst, src, a, -6, 0) is False  # fully outside
    assert blend_alpha(dst, src, a, 0, 0, opacity=0.0) is False
    assert blend_alpha(dst, src, a, -3, -3)  # negative origin clipped


def test_clip_roi_geometry() -> None:
    assert clip_roi(0, 0, 5, 5, 10, 10) == (0, 0, 0, 0, 5, 5)
    assert clip_roi(-2, -3, 5, 5, 10, 10) == (2, 3, 0, 0, 3, 2)
    assert clip_roi(20, 0, 5, 5, 10, 10) is None


def test_additive_saturates() -> None:
    dst = np.full((4, 4, 3), 200, np.uint8)
    blend_additive(dst, np.full((4, 4, 3), 200, np.uint8), 0, 0)
    assert (dst == 255).all()


def test_protect_alpha_cuts_hole_only_where_overlapping() -> None:
    alpha = np.ones((20, 20), np.float32)
    assert protect_alpha(alpha, (0, 0), (100, 100, 120, 120)) is alpha  # no overlap
    out = protect_alpha(alpha, (0, 0), (5, 5, 15, 15), feather_px=0)
    assert out[10, 10] == 0.0 and out[0, 0] == 1.0


def test_scale_cutout_keeps_pair_consistent() -> None:
    bgr, alpha = scale_cutout(np.zeros((20, 10, 3), np.uint8), np.ones((20, 10), np.float32), 0.5)
    assert bgr.shape[:2] == alpha.shape == (10, 5)


def test_envelope_and_easing_bounds() -> None:
    assert envelope(-1, 1, 5, 1) == 0.0 and envelope(5, 1, 5, 1) == 0.0
    assert envelope(0.5, 1, 5, 1) == 0.5 and envelope(2, 1, 5, 1) == 1.0
    assert envelope(4.5, 1, 5, 1) == 0.5
    assert ease_out(-1) == 0.0 and ease_out(2) == 1.0


def test_multiply_map_darkens_and_resizes_map() -> None:
    frame = np.full((40, 40, 3), 200, np.uint8)
    multiply_map(frame, np.full((10, 10), 128, np.uint8))
    assert 98 <= int(frame[0, 0, 0]) <= 102


@pytest.mark.parametrize("scale", [0.25, 0.5])
def test_glow_canvas_draws_inside_roi_only(scale: float) -> None:
    frame = np.zeros((100, 100, 3), np.uint8)
    canvas = GlowCanvas((20, 20, 60, 60), scale)
    canvas.circle((40, 40), 8, (255, 255, 255))
    assert canvas.composite(frame, sigma=3.0)
    assert frame[40, 40].sum() > 0
    assert frame[:20].sum() == 0 and frame[:, 70:].sum() == 0 and frame[70:].sum() == 0


def test_glow_canvas_master_zero_draws_nothing() -> None:
    frame = np.zeros((50, 50, 3), np.uint8)
    canvas = GlowCanvas((0, 0, 50, 50), 0.5)
    canvas.circle((25, 25), 10, (255, 255, 255))
    assert canvas.composite(frame, master=0.0) is False and frame.sum() == 0


def test_prepared_blend_matches_reference_blend() -> None:
    from jutsunami.vfx.compositing import PreparedSprite, blend_prepared
    rng = np.random.default_rng(0)
    bgr = rng.integers(0, 255, (40, 50, 3), dtype=np.uint8)
    alpha = np.zeros((40, 50), np.float32)
    alpha[5:35, 8:44] = 1.0
    alpha[5:35, 8:12] = np.linspace(0.1, 0.9, 4)  # feathered edge
    sprite = PreparedSprite(bgr, alpha)
    for x, y, op in ((10, 10, 1.0), (10, 10, 0.6), (-12, -8, 0.9), (50, 40, 0.8)):
        ref = rng.integers(0, 255, (60, 70, 3), dtype=np.uint8)
        fast = ref.copy()
        blend_alpha(ref, bgr, alpha, x, y, op)
        blend_prepared(fast, sprite, x, y, op)
        assert np.abs(ref.astype(int) - fast.astype(int)).max() <= 2, (x, y, op)
    assert blend_prepared(np.zeros((10, 10, 3), np.uint8), sprite, 100, 100) is False
