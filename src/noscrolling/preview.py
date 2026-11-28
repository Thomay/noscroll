"""Optional debug window: your mirrored camera view with the tracker's numbers on top."""

import tkinter as tk
from collections.abc import Callable

import cv2
import numpy as np

from noscrolling.config import Settings
from noscrolling.tracker import Status

_FONT = cv2.FONT_HERSHEY_SIMPLEX
# Colors are BGR
GREEN, RED, WHITE, DARK = (80, 200, 80), (60, 60, 230), (255, 255, 255), (40, 40, 40)


class PreviewWindow:
    """Tk window that shows camera frames. Keys: q or Esc quits, c recalibrates."""

    def __init__(
        self,
        root: tk.Tk,
        on_quit: Callable[[], None],
        on_recalibrate: Callable[[], None],
    ) -> None:
        window = tk.Toplevel(root)
        window.title("noscrolling preview  (q: quit, c: recalibrate)")
        window.protocol("WM_DELETE_WINDOW", on_quit)
        for key in ("q", "Q", "<Escape>"):  # both cases, in case Caps Lock is on
            window.bind(key, lambda _event: on_quit())
        for key in ("c", "C"):
            window.bind(key, lambda _event: on_recalibrate())
        self._label = tk.Label(window)
        self._label.pack()
        self._photo: tk.PhotoImage | None = None  # keep a reference or Tk shows nothing

    def show(self, frame_bgr: np.ndarray, status: Status, settings: Settings) -> None:
        view = cv2.flip(frame_bgr, 1)  # mirror it, like a selfie camera
        draw_overlay(view, status, settings)
        ok, ppm = cv2.imencode(".ppm", view)  # Tk reads PPM natively, no Pillow needed
        if ok:
            self._photo = tk.PhotoImage(master=self._label, data=ppm.tobytes(), format="PPM")
            self._label.configure(image=self._photo)


def headline(status: Status, settings: Settings) -> tuple[str, tuple[int, int, int]]:
    """The overlay's main line and its color."""
    if not status.calibrated:
        return f"CALIBRATING {status.calibration_progress:.0%}: look at your screen", WHITE
    if not status.face:
        return f"NO FACE ({status.no_face_for:.0f} s)", WHITE
    if status.score >= 1:
        return f"LOOKING DOWN {status.down_for:.1f} / {settings.trigger_s:g} s", RED
    return "WATCHING", GREEN


def draw_overlay(frame: np.ndarray, status: Status, settings: Settings) -> None:
    """Draw the tracker state onto a BGR frame, in place."""
    text, color = headline(status, settings)
    details = (
        f"head {status.d_pitch:+5.1f} deg   eyes {status.d_eye:+.2f}   "
        f"blink {status.blink:.2f}   strikes {status.strikes}"
    )
    height, width = frame.shape[:2]
    cv2.rectangle(frame, (0, 0), (width, 64), DARK, -1)
    cv2.putText(frame, text, (10, 26), _FONT, 0.7, color, 2, cv2.LINE_AA)
    cv2.putText(frame, details, (10, 52), _FONT, 0.5, WHITE, 1, cv2.LINE_AA)

    # Score bar from 0 to 2. The white tick marks 1.0, where "looking down" starts.
    left, right, top, bottom = 10, width - 10, height - 24, height - 10
    cv2.rectangle(frame, (left, top), (right, bottom), DARK, -1)
    fill = int((right - left) * min(max(status.score, 0.0), 2.0) / 2)
    if fill > 0:
        bar_color = RED if status.score >= 1 else GREEN
        cv2.rectangle(frame, (left, top), (left + fill, bottom), bar_color, -1)
    middle = (left + right) // 2
    cv2.line(frame, (middle, top - 4), (middle, bottom + 4), WHITE, 2)
