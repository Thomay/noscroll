"""Decides when you've been looking down long enough to deserve a roast.

Pure logic: call update() once per frame with the latest reading (None = no face)
and the current time. No camera, clock or windows involved, so it's easy to test.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from statistics import median
from typing import TYPE_CHECKING

from noscrolling.config import Settings

if TYPE_CHECKING:
    from noscrolling.detector import FaceReading

log = logging.getLogger(__name__)


@dataclass
class Status:
    """Latest tracker state, for the preview overlay and logs."""

    calibrated: bool = False
    calibration_progress: float = 0.0  # 0..1 while calibrating
    face: bool = False  # face seen in the latest frame
    no_face_for: float = 0.0  # seconds since a face was last seen
    d_pitch: float = 0.0  # head tilt below the baseline, in degrees
    d_eye: float = 0.0  # eye-down change from the baseline
    blink: float = 0.0
    score: float = 0.0  # 1.0 or more = looking down
    down_for: float = 0.0  # seconds in the current streak
    strikes: int = 0  # roasts so far


class LookDownTracker:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.status = Status()
        self._last_update: float | None = None
        self._face_lost_since: float | None = None
        self.recalibrate()

    def recalibrate(self) -> None:
        """Forget the baseline and learn it again. Also resets the streak and cooldown."""
        self._samples: list[FaceReading] = []
        self._base_pitch = 0.0
        self._base_eye = 0.0
        self._streak_start: float | None = None
        self._last_down = 0.0
        self._up_since: float | None = None
        self._last_alert: float | None = None
        self.status.calibrated = False
        self.status.calibration_progress = 0.0
        self.status.down_for = 0.0
        self._clear_signals()
        log.info("Calibrating: look at your screen like you normally do.")

    def update(self, reading: FaceReading | None, now: float) -> bool:
        """Feed one frame. Returns True when it's time for a roast."""
        s = self.settings
        stalled = self._last_update is not None and now - self._last_update > s.face_lost_hold_s
        dt = 0.0 if self._last_update is None or stalled else now - self._last_update
        self._last_update = now
        if stalled:  # no frames for a while (laptop asleep): start fresh
            self._streak_start = None
            self._samples.clear()
        self._track_face(reading, now)

        if not self.status.calibrated:
            self._calibrate(reading)
            return False
        if reading is None:
            self._carry_streak(now)
            return False  # never roast without seeing a face: you may have walked away

        score = self._score(reading)
        if abs(score) < s.drift_max_score:
            self._drift(reading, dt)
        if self._baseline_is_off(score, now):
            self.recalibrate()
            return False

        looking_down = score >= 1.0
        if looking_down:
            if self._streak_start is None:
                self._streak_start = now
            self._last_down = now
        elif self._streak_start is not None and now - self._last_down > s.release_s:
            self._streak_start = None
        self._update_down_for(now)

        cooled_down = self._last_alert is None or now - self._last_alert >= s.cooldown_s
        if looking_down and self.status.down_for >= s.trigger_s and cooled_down:
            self._last_alert = now
            self.status.strikes += 1
            return True
        return False

    def _track_face(self, reading: FaceReading | None, now: float) -> None:
        if reading is None:
            if self._face_lost_since is None:
                self._face_lost_since = now
            self.status.no_face_for = now - self._face_lost_since
            self._clear_signals()
        else:
            self._face_lost_since = None
            self.status.no_face_for = 0.0
        self.status.face = reading is not None

    def _calibrate(self, reading: FaceReading | None) -> None:
        s = self.settings
        if reading is None:
            # A long absence means you may come back in another pose: don't mix the two.
            if self.status.no_face_for > s.face_lost_hold_s:
                self._samples.clear()
        else:
            self._samples.append(reading)
        self.status.calibration_progress = len(self._samples) / s.calibration_frames
        if len(self._samples) < s.calibration_frames:
            return

        pitches = [r.pitch_deg for r in self._samples]
        if max(pitches) - min(pitches) > s.calibration_max_spread_deg:
            log.info("You moved during calibration. Starting over: look at your screen.")
            self._samples.clear()
            self.status.calibration_progress = 0.0
            return

        self._base_pitch = median(pitches)
        self._base_eye = median(r.eye_down for r in self._samples)
        self._samples.clear()
        self.status.calibrated = True
        log.info(
            "Calibrated (head %+.1f deg, eyes %+.2f). Watching you now.",
            self._base_pitch,
            self._base_eye,
        )

    def _carry_streak(self, now: float) -> None:
        """Face lost: keep a streak alive for a moment, since a face looking steeply
        down often drops out. Walking away ends it after face_lost_hold_s."""
        self._up_since = None
        if self._streak_start is not None:
            if now - self._face_lost_since > self.settings.face_lost_hold_s:
                self._streak_start = None
            else:
                self._last_down = now  # a glance up right after the face returns won't end it
        self._update_down_for(now)

    def _score(self, reading: FaceReading) -> float:
        """Combine head and eye signals. 1.0 or more means looking down."""
        s = self.settings
        d_pitch = reading.pitch_deg - self._base_pitch
        d_eye = reading.eye_down - self._base_eye
        # Eyes alone can trigger a roast, but can't cancel more than half of a clear
        # head drop: eye scores get noisy when the eyelids drop.
        eye_term = min(max(d_eye / s.eye_threshold, -0.5), 1.5)
        score = d_pitch / s.pitch_threshold_deg + eye_term

        self.status.d_pitch = d_pitch
        self.status.d_eye = d_eye
        self.status.blink = reading.blink
        self.status.score = score
        return score

    def _drift(self, reading: FaceReading, dt: float) -> None:
        """Let the baseline slowly follow posture changes (slouching, moving the chair)."""
        a = min(1.0, dt / self.settings.drift_time_s)
        self._base_pitch += a * (reading.pitch_deg - self._base_pitch)
        self._base_eye += a * (reading.eye_down - self._base_eye)

    def _baseline_is_off(self, score: float, now: float) -> bool:
        """Looking far *above* the baseline for a long time means it was learned wrong,
        e.g. while you were on your phone during calibration."""
        if score > -1.0:
            self._up_since = None
            return False
        if self._up_since is None:
            self._up_since = now
        if now - self._up_since < self.settings.auto_recalibrate_s:
            return False
        log.info("Your normal pose seems to have changed.")
        return True

    def _clear_signals(self) -> None:
        self.status.d_pitch = self.status.d_eye = self.status.blink = self.status.score = 0.0

    def _update_down_for(self, now: float) -> None:
        start = self._streak_start
        self.status.down_for = 0.0 if start is None else now - start
