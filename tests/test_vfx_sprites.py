import json

import cv2
import numpy as np

from jutsunami.vfx.sprites import (AssetLoadError, SpriteCache, SpriteSheet, load_sprite_sheet,
                                   load_sprite_sheet_with_sidecar, procedural_smoke_sheet)


def make_sheet_png(path, cols=3, rows=2, cell=8, channels=4):
    img = np.zeros((rows * cell, cols * cell, channels), np.uint8)
    for i in range(cols * rows):
        r, c = divmod(i, cols)
        img[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell, :3] = 10 * (i + 1)
        if channels == 4:
            img[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell, 3] = 255
    cv2.imwrite(str(path), img)


def raises_asset_error(fn) -> bool:
    try:
        fn()
    except AssetLoadError:
        return True
    return False


def test_grid_slicing_order_and_alpha(tmp_path) -> None:
    png = tmp_path / "s.png"
    make_sheet_png(png)
    sheet = load_sprite_sheet(png, 3, 2, fps=10)
    assert len(sheet.frames) == 6
    assert int(sheet.frames[4].bgr[0, 0, 0]) == 50  # row 1, col 1
    assert sheet.frames[0].alpha.max() == 1.0 and sheet.frames[0].bgr.shape == (8, 8, 3)


def test_playback_uses_frame_time_not_frame_count(tmp_path) -> None:
    png = tmp_path / "s.png"
    make_sheet_png(png)
    sheet = load_sprite_sheet(png, 3, 2, fps=10)
    assert sheet.frame_index(0.0) == 0 and sheet.frame_index(0.25) == 2
    assert sheet.frame_index(99.0) == 5 and sheet.finished(0.6) and not sheet.finished(0.3)
    looping = SpriteSheet(sheet.frames, 10.0, loop=True)
    assert looping.frame_index(0.65) == 0 and not looping.finished(99.0)
    # irregular timestamps map to the same frames regardless of how many frames were rendered
    assert [sheet.frame_index(t) for t in (0.0, 0.01, 0.33, 0.34)] == [0, 0, 3, 3]


def test_partial_frame_count(tmp_path) -> None:
    png = tmp_path / "s.png"
    make_sheet_png(png)
    assert len(load_sprite_sheet(png, 3, 2, frame_count=4).frames) == 4


def test_asset_failures_raise_asset_load_error(tmp_path) -> None:
    png = tmp_path / "s.png"
    make_sheet_png(png)
    assert raises_asset_error(lambda: load_sprite_sheet(tmp_path / "missing.png", 1, 1))
    assert raises_asset_error(lambda: load_sprite_sheet(png, 5, 2))  # not divisible
    assert raises_asset_error(lambda: load_sprite_sheet(png, 3, 2, frame_count=9))
    assert raises_asset_error(lambda: load_sprite_sheet(png, 0, 2))
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"not an image")
    assert raises_asset_error(lambda: load_sprite_sheet(bad, 1, 1))
    opaque = tmp_path / "opaque.png"
    make_sheet_png(opaque, channels=3)
    assert raises_asset_error(lambda: load_sprite_sheet(opaque, 3, 2))
    assert len(load_sprite_sheet(opaque, 3, 2, additive=True).frames) == 6


def test_sidecar_loading_and_errors(tmp_path) -> None:
    png = tmp_path / "s.png"
    make_sheet_png(png)
    side = tmp_path / "s.json"
    side.write_text(json.dumps({"cols": 3, "rows": 2, "fps": 12, "loop": True, "blend": "additive",
                                "pivot": [0.5, 1.0]}))
    sheet = load_sprite_sheet_with_sidecar(png, side)
    assert sheet.loop and sheet.additive and sheet.fps == 12.0 and sheet.pivot == (0.5, 1.0)
    side.write_text("{not json")
    assert raises_asset_error(lambda: load_sprite_sheet_with_sidecar(png, side))
    side.write_text(json.dumps({"rows": 2}))
    assert raises_asset_error(lambda: load_sprite_sheet_with_sidecar(png, side))
    assert raises_asset_error(lambda: load_sprite_sheet_with_sidecar(png, tmp_path / "nope.json"))


def test_cache_decodes_once_and_remembers_failures(tmp_path) -> None:
    png = tmp_path / "s.png"
    make_sheet_png(png)
    cache, calls = SpriteCache(), []

    def loader():
        calls.append(1)
        return load_sprite_sheet(png, 3, 2)

    assert cache.get("ok", loader) is cache.get("ok", loader) and len(calls) == 1
    bad_calls = []

    def bad_loader():
        bad_calls.append(1)
        return load_sprite_sheet(tmp_path / "missing.png", 1, 1)

    assert cache.get("bad", bad_loader) is None and cache.get("bad", bad_loader) is None
    assert len(bad_calls) == 1 and "bad" in cache.errors


def test_procedural_smoke_is_deterministic_and_cached() -> None:
    a, b = procedural_smoke_sheet(), procedural_smoke_sheet()
    assert a is b and len(a.frames) == 12
    c = procedural_smoke_sheet(32, 6, 99)
    assert len(c.frames) == 6 and c.frames[0].bgr.shape == (32, 32, 3)
    assert all(0.0 <= f.alpha.min() and f.alpha.max() <= 1.0 for f in a.frames)
    assert np.array_equal(procedural_smoke_sheet(32, 6, 99).frames[2].alpha, c.frames[2].alpha)
