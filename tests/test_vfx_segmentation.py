import numpy as np

from jutsunami.vfx.config import VfxConfig
from jutsunami.vfx.segmentation import (Cutout, CutoutFailure, InlineExecutor, SegmentationService,
                                        SegmenterUnavailable, extract_cutout)

CFG = VfxConfig()


def scene(h=240, w=320):
    frame = np.random.default_rng(1).integers(0, 255, (h, w, 3), dtype=np.uint8)
    mask = np.zeros((h, w), np.float32)
    mask[40:h, 110:210] = 1.0
    return frame, mask


def test_cutout_contains_real_pixels_and_bbox() -> None:
    frame, mask = scene()
    cut = extract_cutout(frame, mask, CFG)
    assert isinstance(cut, Cutout)
    x0, y0, x1, y1 = cut.bbox
    assert x0 <= 110 and x1 >= 210 and y0 <= 40 and y1 == 240
    inner = cut.bgr[10:20, 20:30]
    assert np.array_equal(inner, frame[y0 + 10:y0 + 20, x0 + 20:x0 + 30])  # actual captured pixels
    assert cut.alpha[50, 50] >= 0.99 and cut.touches_bottom and not cut.touches_sides


def test_alpha_is_soft_at_edges_and_bounded() -> None:
    import cv2

    frame, mask = scene()
    soft = cv2.GaussianBlur(mask, (0, 0), 2.0)
    cut = extract_cutout(frame, soft, CFG)
    assert isinstance(cut, Cutout)
    assert cut.alpha.min() >= 0.0 and cut.alpha.max() <= 1.0
    edge = cut.alpha[(cut.alpha > 0.02) & (cut.alpha < 0.98)]
    assert edge.size > 0  # feathered edge, not a hard cut-out


def failure_reason(result) -> str:
    assert isinstance(result, CutoutFailure)
    return result.reason


def test_rejects_empty_tiny_and_overlarge_masks() -> None:
    frame, _ = scene()
    assert "no person" in failure_reason(extract_cutout(frame, np.zeros((240, 320)), CFG))
    tiny = np.zeros((240, 320), np.float32)
    tiny[100:104, 100:104] = 1.0
    assert "no person" in failure_reason(extract_cutout(frame, tiny, CFG))
    assert "background leak" in failure_reason(extract_cutout(frame, np.ones((240, 320)), CFG))


def test_rejects_low_confidence_and_invalid_masks() -> None:
    frame, mask = scene()
    blotchy = np.where(mask > 0, 0.6, 0.4).astype(np.float32)  # decisive nowhere
    blotchy[60:200, 120:200] = 0.56
    assert "low-confidence" in failure_reason(extract_cutout(frame, blotchy, CFG))
    assert "invalid" in failure_reason(extract_cutout(frame, None, CFG))
    assert "invalid" in failure_reason(extract_cutout(frame, np.zeros((3, 3, 3)), CFG))
    assert "invalid" in failure_reason(extract_cutout(np.zeros((0, 0, 3), np.uint8), mask, CFG))


def test_nan_mask_values_are_treated_as_background() -> None:
    frame, mask = scene()
    mask[0, 0] = np.nan
    assert isinstance(extract_cutout(frame, mask, CFG), Cutout)


def test_mask_of_different_resolution_is_resampled() -> None:
    frame, mask = scene()
    small = mask[::2, ::2].copy()
    cut = extract_cutout(frame, small, CFG)
    assert isinstance(cut, Cutout) and cut.frame_size == (320, 240)


def test_only_largest_component_is_kept() -> None:
    frame, mask = scene()
    mask[10:40, 10:40] = 1.0  # a second, smaller blob (e.g. a hand-held object/background leak)
    cut = extract_cutout(frame, mask, CFG)
    assert isinstance(cut, Cutout) and cut.bbox[0] > 50  # small blob at x=10 excluded


def test_service_reports_failures_instead_of_raising() -> None:
    frame, mask = scene()

    class Good:
        def segment(self, f):
            return mask

        def close(self):
            pass

    class Boom(Good):
        def segment(self, f):
            raise RuntimeError("model exploded")

    def unavailable():
        raise SegmenterUnavailable("MediaPipe missing")

    ok = SegmentationService(CFG, Good, InlineExecutor()).submit(frame).result()
    assert isinstance(ok, Cutout)
    err = SegmentationService(CFG, Boom, InlineExecutor()).submit(frame).result()
    assert "segmentation error" in failure_reason(err)
    missing = SegmentationService(CFG, unavailable, InlineExecutor()).submit(frame).result()
    assert "MediaPipe missing" in failure_reason(missing)
    disabled = SegmentationService(CFG, None, InlineExecutor()).submit(frame).result()
    assert "disabled" in failure_reason(disabled)


def test_service_with_real_thread_executor_returns_result() -> None:
    frame, mask = scene()

    class Good:
        def segment(self, f):
            return mask

        def close(self):
            pass

    service = SegmentationService(CFG, Good)
    try:
        assert isinstance(service.submit(frame).result(timeout=5), Cutout)
    finally:
        service.close()
