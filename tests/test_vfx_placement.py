import pytest

from jutsunami.vfx.config import VfxConfig
from jutsunami.vfx.placement import plan_clone_placements

CFG = VfxConfig()


def inside(p, size, margin=0):
    return p.x >= margin and p.y >= 0 and p.x + p.width <= size[0] - margin and \
        p.y + p.height <= size[1]


@pytest.mark.parametrize("size", [(320, 240), (640, 480), (1280, 720), (1920, 1080)])
def test_two_clones_flank_person_inside_frame(size) -> None:
    w, h = size
    person = (0.42 * w, 0.2 * h, 0.58 * w, float(h))
    plan = plan_clone_placements((int(0.16 * w), int(0.8 * h)), person, size, CFG, True)
    assert len(plan.placements) == 2 and not plan.notes
    left, right = sorted(plan.placements, key=lambda p: p.x)
    assert left.side == "left" and right.side == "right"
    assert all(inside(p, size) for p in plan.placements)
    assert left.x + left.width <= person[0] and right.x >= person[2]  # no overlap with original
    assert left.y + left.height == h and right.y + right.height == h  # feet on frame bottom


def test_clones_shrink_when_space_is_tight_but_respect_min_scale() -> None:
    size = (320, 240)
    person = (100.0, 40.0, 220.0, 240.0)  # 120 px wide in a 320 frame
    plan = plan_clone_placements((110, 190), person, size, CFG, True)
    assert plan.placements and all(p.scale >= CFG.clone_min_scale - 1e-6 for p in plan.placements)
    assert all(inside(p, size) for p in plan.placements)
    assert all(p.scale < CFG.clone_scale for p in plan.placements)


def test_single_clone_with_note_when_only_one_side_has_room() -> None:
    size = (320, 240)
    person = (20.0, 40.0, 150.0, 240.0)  # hugging the left edge
    plan = plan_clone_placements((100, 190), person, size, CFG, True)
    assert len(plan.placements) == 1 and plan.placements[0].side == "right"
    assert "insufficient space" in plan.notes[0]


def test_empty_plan_when_nothing_fits() -> None:
    size = (320, 240)
    person = (5.0, 10.0, 315.0, 240.0)  # fills the frame
    plan = plan_clone_placements((300, 230), person, size, CFG, True)
    assert plan.placements == () and "insufficient space" in plan.notes[0]


def test_full_body_clones_stand_on_the_persons_feet_line() -> None:
    size = (640, 480)
    person = (280.0, 60.0, 360.0, 400.0)  # feet at y=400, not the frame bottom
    plan = plan_clone_placements((80, 340), person, size, CFG, False)
    assert plan.placements and all(p.y + p.height == 400 for p in plan.placements)


def test_clone_too_tall_for_frame_is_scaled_down_or_rejected() -> None:
    plan = plan_clone_placements((100, 400), (200.0, 0.0, 300.0, 240.0), (640, 240), CFG, True)
    assert all(p.y >= 0 for p in plan.placements)


def test_single_clone_config() -> None:
    cfg = VfxConfig(clone_count=1)
    plan = plan_clone_placements((100, 200), (270.0, 40.0, 370.0, 480.0), (640, 480), cfg, True)
    assert len(plan.placements) == 1


def test_config_validation() -> None:
    for bad in ({"quality": "ultra"}, {"clone_count": 3}, {"clone_min_scale": 2.0}):
        try:
            VfxConfig(**bad)
        except ValueError:
            continue
        raise AssertionError(f"accepted invalid config {bad}")
