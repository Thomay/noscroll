import pytest

from noscrolling.config import Settings
from noscrolling.detector import FaceReading
from noscrolling.tracker import LookDownTracker

DT = 0.1  # 10 fps
SCREEN = FaceReading(pitch_deg=5.0, yaw_deg=0.0, eye_down=0.1, blink=0.1)
PHONE = FaceReading(pitch_deg=30.0, yaw_deg=0.0, eye_down=0.5, blink=0.4)


class Feed:
    """Drives a tracker with a fake clock."""

    def __init__(self, **settings: float) -> None:
        self.tracker = LookDownTracker(Settings(**settings))
        self.t = 0.0

    def run(self, reading: FaceReading | None, seconds: float) -> list[float]:
        """Feed the same reading every DT for `seconds`; return when alerts fired."""
        alerts = []
        for _ in range(round(seconds / DT)):
            self.t += DT
            if self.tracker.update(reading, self.t):
                alerts.append(round(self.t, 1))
        return alerts

    def calibrate(self) -> "Feed":
        self.run(SCREEN, 2.0)
        assert self.tracker.status.calibrated
        return self


def test_calibration_waits_for_a_face() -> None:
    feed = Feed()
    feed.run(None, 10)
    assert not feed.tracker.status.calibrated
    feed.run(SCREEN, 2.0)
    assert feed.tracker.status.calibrated


def test_calibration_restarts_when_you_move() -> None:
    feed = Feed()
    feed.run(SCREEN, 1.0)
    feed.run(FaceReading(20.0, 0.0, 0.1, 0.1), 1.0)  # 15 deg spread > 8
    assert not feed.tracker.status.calibrated
    feed.run(SCREEN, 2.0)
    assert feed.tracker.status.calibrated


def test_screen_is_never_down() -> None:
    feed = Feed().calibrate()
    assert feed.run(SCREEN, 120) == []
    assert feed.tracker.status.score == pytest.approx(0, abs=1e-9)


def test_roast_after_trigger_time() -> None:
    feed = Feed(trigger_s=10).calibrate()
    start = feed.t
    alerts = feed.run(PHONE, 15)
    assert len(alerts) == 1
    assert alerts[0] - start == pytest.approx(10.1, abs=0.15)


def test_short_glance_up_keeps_the_streak() -> None:
    feed = Feed(trigger_s=10).calibrate()
    feed.run(PHONE, 6)
    feed.run(SCREEN, 0.5)  # under release_s
    assert len(feed.run(PHONE, 4)) == 1


def test_long_glance_up_ends_the_streak() -> None:
    feed = Feed(trigger_s=10).calibrate()
    feed.run(PHONE, 6)
    feed.run(SCREEN, 2)  # over release_s
    assert feed.run(PHONE, 9) == []


def test_roasts_repeat_every_cooldown() -> None:
    feed = Feed(trigger_s=10, cooldown_s=30).calibrate()
    start = feed.t
    alerts = feed.run(PHONE, 75)
    assert [round(a - start) for a in alerts] == [10, 40, 70]
    assert feed.tracker.status.strikes == 3


def test_lost_face_carries_streak_but_never_fires() -> None:
    feed = Feed(trigger_s=10, face_lost_hold_s=5).calibrate()
    feed.run(PHONE, 8)
    assert feed.run(None, 4) == []  # streak passes 10 s while the face is lost
    assert len(feed.run(PHONE, 0.1)) == 1  # fires as soon as the face is back, looking down


def test_walking_away_never_fires() -> None:
    feed = Feed(trigger_s=10).calibrate()
    feed.run(PHONE, 8)
    assert feed.run(None, 120) == []


def test_face_lost_too_long_ends_the_streak() -> None:
    feed = Feed(trigger_s=10, face_lost_hold_s=5).calibrate()
    feed.run(PHONE, 8)
    feed.run(None, 6)
    assert feed.run(PHONE, 9) == []


def test_glance_up_right_after_face_returns_keeps_the_streak() -> None:
    feed = Feed(trigger_s=10, face_lost_hold_s=5).calibrate()
    feed.run(PHONE, 3)
    feed.run(None, 1.5)
    feed.run(SCREEN, 0.3)  # under release_s
    assert len(feed.run(PHONE, 8)) == 1


def test_lost_face_clears_stale_numbers() -> None:
    feed = Feed().calibrate()
    feed.run(PHONE, 1)
    feed.run(None, 0.1)
    assert feed.tracker.status.score == 0 and feed.tracker.status.d_pitch == 0


def test_short_stall_keeps_the_streak() -> None:
    feed = Feed(trigger_s=10).calibrate()
    feed.run(PHONE, 8)
    feed.t += 1.5  # one slow frame
    assert len(feed.run(PHONE, 1)) == 1


def test_long_frame_gap_resets_the_streak() -> None:
    feed = Feed(trigger_s=10).calibrate()
    feed.run(PHONE, 8)
    feed.t += 30  # laptop asleep: no frames at all
    assert feed.run(PHONE, 9) == []


def test_calibration_starts_over_after_a_long_absence() -> None:
    feed = Feed()
    feed.run(SCREEN, 1.5)  # 15 of 20 samples
    feed.run(None, 10)
    feed.run(FaceReading(-2.5, 0.0, 0.1, 0.1), 0.5)
    assert not feed.tracker.status.calibrated  # old samples were dropped, not mixed in


def test_recalibrates_when_calibrated_on_the_phone() -> None:
    feed = Feed(trigger_s=10, auto_recalibrate_s=60)
    feed.run(PHONE, 2)  # oops: calibrated while scrolling
    assert feed.tracker.status.calibrated
    feed.run(SCREEN, 63)  # back at work, far "above" that baseline
    assert feed.tracker.status.calibrated
    assert feed.tracker.status.score == pytest.approx(0, abs=1e-9)
    assert len(feed.run(PHONE, 11)) == 1


def test_recalibrate_resets_cooldown() -> None:
    feed = Feed(trigger_s=10, cooldown_s=300).calibrate()
    assert len(feed.run(PHONE, 11)) == 1
    feed.tracker.recalibrate()
    feed.calibrate()
    assert len(feed.run(PHONE, 11)) == 1  # not blocked by the old cooldown


def test_eyes_alone_can_trigger() -> None:
    feed = Feed(trigger_s=10).calibrate()
    # Head a hair *above* the baseline, eyes clearly down.
    eyes_down = FaceReading(pitch_deg=4.0, yaw_deg=0.0, eye_down=0.7, blink=0.3)
    assert len(feed.run(eyes_down, 11)) == 1


def test_eyes_up_cancel_only_half_a_head_drop() -> None:
    feed = Feed().calibrate()
    feed.run(FaceReading(pitch_deg=25.0, yaw_deg=0.0, eye_down=-1.0, blink=0.1), 0.1)
    # head: 20/15 = 1.33, eyes clamped at -0.5
    assert feed.tracker.status.score == pytest.approx(20 / 15 - 0.5)


def test_baseline_follows_slow_posture_change() -> None:
    feed = Feed().calibrate()
    slouched = FaceReading(pitch_deg=8.0, yaw_deg=0.0, eye_down=0.1, blink=0.1)  # score 0.2
    feed.run(slouched, 600)
    assert feed.tracker.status.d_pitch == pytest.approx(0, abs=0.1)


def test_baseline_ignores_looking_down() -> None:
    feed = Feed(trigger_s=1000).calibrate()
    feed.run(PHONE, 600)
    assert feed.tracker.status.d_pitch == pytest.approx(25)
