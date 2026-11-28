"""Command line entry point: camera -> detector -> tracker -> alert, in one loop."""

import argparse
import logging
import math
import signal
import sys
import time
import tkinter as tk

import numpy as np

from noscrolling import __version__
from noscrolling.alerts import PopupAlert
from noscrolling.camera import Camera, CameraError
from noscrolling.config import Settings
from noscrolling.detector import FaceAnalyzer
from noscrolling.preview import PreviewWindow
from noscrolling.roasts import RoastBag
from noscrolling.tracker import LookDownTracker

log = logging.getLogger("noscrolling")

NO_FACE_WARNING_S = 30.0  # warn once when no face has been seen this long
NO_CAMERA_FRAME = np.zeros((480, 640, 3), np.uint8)  # shown in the preview during outages


def main(argv: list[str] | None = None) -> None:
    settings, verbose = parse_args(argv)
    logging.basicConfig(format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")
    log.setLevel(logging.DEBUG if verbose else logging.INFO)
    try:
        App(settings).run()
    except CameraError as error:
        log.error("%s", error)
        sys.exit(1)


def parse_args(argv: list[str] | None = None) -> tuple[Settings, bool]:
    """Turn command line flags into Settings. Also returns the --verbose flag."""
    defaults = Settings()
    parser = argparse.ArgumentParser(
        prog="noscrolling",
        description="Watches your webcam and roasts you when you look down at your phone.",
    )
    parser.add_argument("--preview", action="store_true", help="show the camera with debug info")
    parser.add_argument(
        "--camera",
        type=int,
        default=defaults.camera_index,
        metavar="N",
        help="webcam index (default: %(default)s)",
    )
    parser.add_argument(
        "--trigger",
        type=seconds,
        default=defaults.trigger_s,
        metavar="SECONDS",
        help="looking down this long earns a roast (default: %(default)s)",
    )
    parser.add_argument(
        "--cooldown",
        type=seconds,
        default=defaults.cooldown_s,
        metavar="SECONDS",
        help="minimum time between roasts (default: %(default)s)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="log detection values")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    settings = Settings(
        camera_index=args.camera,
        trigger_s=args.trigger,
        cooldown_s=args.cooldown,
        preview=args.preview,
    )
    return settings, args.verbose


def seconds(text: str) -> float:
    """argparse type: a positive, finite number of seconds."""
    value = float(text)
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError(f"{text!r} is not a positive number of seconds")
    return value


class App:
    """Owns the windows, camera and model, and runs the main loop."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.running = True
        self.tracker = LookDownTracker(settings)
        self.roasts = RoastBag()

        _enable_dpi_awareness()
        self.root = tk.Tk()
        self.root.withdraw()  # only the popup and the preview are visible
        self.alert = PopupAlert(
            self.root, sound=settings.sound, on_recalibrate=self.tracker.recalibrate
        )
        self.preview = None
        if settings.preview:
            self.preview = PreviewWindow(self.root, self.stop, self.tracker.recalibrate)

        self._no_face_warned = False
        self._next_debug_log = 0.0

    def stop(self, *_: object) -> None:
        """Ask the loop to finish (Ctrl+C, q, or closing the preview)."""
        self.running = False

    def run(self) -> None:
        previous_handler = signal.signal(signal.SIGINT, self.stop)
        period = 1.0 / self.settings.fps
        try:
            with (
                Camera(self.settings.camera_index, on_reopen=self.tracker.recalibrate) as camera,
                FaceAnalyzer() as analyzer,
            ):
                log.info("Running. Press Ctrl+C to quit.")
                while self.running:
                    started = time.perf_counter()
                    self._tick(camera, analyzer, started)
                    self.root.update()  # keeps the windows responsive
                    time.sleep(max(0.0, period - (time.perf_counter() - started)))
        finally:
            self.root.destroy()
            signal.signal(signal.SIGINT, previous_handler)
        log.info("Bye. Strikes this session: %d.", self.tracker.status.strikes)

    def _tick(self, camera: Camera, analyzer: FaceAnalyzer, now: float) -> None:
        frame = camera.read()
        reading = analyzer.analyze(frame) if frame is not None else None
        status = self.tracker.status

        if self.tracker.update(reading, now):
            log.info("Strike %d: looked down for %.0f s.", status.strikes, status.down_for)
            self.alert.show(f"Strike {status.strikes}", self.roasts.next())
        if self.preview is not None:
            shown = frame if frame is not None else NO_CAMERA_FRAME
            self.preview.show(shown, status, self.settings)

        # Only blame a covered camera when the camera itself is working.
        if frame is not None and status.no_face_for >= NO_FACE_WARNING_S:
            if not self._no_face_warned:
                log.warning("No face for %.0f s. Is the camera covered?", NO_FACE_WARNING_S)
                self._no_face_warned = True
        elif status.face:
            self._no_face_warned = False

        if log.isEnabledFor(logging.DEBUG) and now >= self._next_debug_log:
            self._next_debug_log = now + 1.0
            log.debug(
                "face=%s head=%+.1f eyes=%+.2f score=%.2f down=%.1fs",
                status.face,
                status.d_pitch,
                status.d_eye,
                status.score,
                status.down_for,
            )


def _enable_dpi_awareness() -> None:
    """Sharp text on scaled Windows displays (125%, 150%...)."""
    if sys.platform == "win32":
        import ctypes

        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass
