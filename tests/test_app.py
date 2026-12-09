import cv2
import numpy as np

from jutsunami import app
from jutsunami.domain import AppState, Decision
from jutsunami.moves import MOVES
from jutsunami.presentation import draw_effect, draw_hud


class ClosedCapture:
    def isOpened(self) -> bool:
        return False

    def release(self) -> None:
        pass


def test_camera_failure_is_graceful(monkeypatch, capsys) -> None:
    monkeypatch.setattr(cv2, "VideoCapture", lambda *_: ClosedCapture())
    assert app.run() == 2
    assert "could not be opened" in capsys.readouterr().out


def test_ui_renders_activated_state() -> None:
    frame = np.zeros((360, 640, 3), dtype=np.uint8)
    decision = Decision(AppState.ACTIVATED, activated=MOVES["shadow_clone"], message="activated")
    draw_effect(frame, decision, 0.3)
    draw_hud(frame, decision, 30.0, True)
    assert np.count_nonzero(frame) > 0


def test_all_required_franchises_have_moves() -> None:
    assert {move.franchise for move in MOVES.values()} == {
        "Naruto", "Dragon Ball", "Jujutsu Kaisen", "One Piece"
    }
