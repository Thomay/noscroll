import numpy as np
import pytest

from noscrolling.cli import parse_args
from noscrolling.config import Settings
from noscrolling.preview import GREEN, RED, WHITE, draw_overlay, headline
from noscrolling.tracker import Status


def test_defaults() -> None:
    settings, verbose = parse_args([])
    assert settings == Settings()
    assert not verbose


def test_flags_map_to_settings() -> None:
    settings, verbose = parse_args(["--preview", "--camera", "1", "--trigger", "5", "-v"])
    assert settings.preview and settings.camera_index == 1 and settings.trigger_s == 5
    assert verbose


@pytest.mark.parametrize("value", ["0", "-1", "nan", "inf", "abc"])
def test_rejects_bad_seconds(value: str) -> None:
    with pytest.raises(SystemExit):
        parse_args(["--trigger", value])


@pytest.mark.parametrize(
    ("status", "start", "color"),
    [
        (Status(), "CALIBRATING", WHITE),
        (Status(calibrated=True, face=False, no_face_for=12), "NO FACE", WHITE),
        (Status(calibrated=True, face=True, score=0.4), "WATCHING", GREEN),
        (Status(calibrated=True, face=True, score=3.0, down_for=7.5), "LOOKING DOWN", RED),
    ],
)
def test_headline_matches_state(status: Status, start: str, color: tuple) -> None:
    text, text_color = headline(status, Settings())
    assert text.startswith(start) and text_color == color


def test_headline_keeps_fractional_trigger() -> None:
    status = Status(calibrated=True, face=True, score=2.0, down_for=1.0)
    assert "/ 2.5 s" in headline(status, Settings(trigger_s=2.5))[0]


def _has_red_bar(score: float) -> bool:
    frame = np.zeros((480, 640, 3), np.uint8)
    draw_overlay(frame, Status(calibrated=True, face=True, score=score), Settings())
    bar = frame[456:470, 10:630]
    return bool((bar == RED).all(axis=-1).any())


def test_score_bar_turns_red_only_when_looking_down() -> None:
    assert _has_red_bar(1.5)
    assert not _has_red_bar(0.5)
    assert not _has_red_bar(-4.0)
