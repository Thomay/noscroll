"""Webcam capture that survives the camera being busy or unplugged."""

import logging
import sys
import time
from collections.abc import Callable
from typing import Self

import cv2
import numpy as np

log = logging.getLogger(__name__)

_GIVE_UP_AFTER_S = 2.0  # reopen the camera after failing to read for this long
_RETRY_EVERY_S = 3.0  # how often to try reopening it
_FIRST_FRAME_TIMEOUT_S = 1.0  # a freshly opened camera must deliver a frame this fast


class CameraError(RuntimeError):
    """The camera could not be opened at startup."""


class Camera:
    """Reads frames from a webcam. read() returns None while the camera is unavailable.

    `on_reopen` is called when the camera comes back after an outage (it may have moved).
    """

    def __init__(self, index: int = 0, on_reopen: Callable[[], None] | None = None) -> None:
        self._index = index
        self._on_reopen = on_reopen
        self._cap: cv2.VideoCapture | None = None
        self._failing_since: float | None = None
        self._next_retry = 0.0
        if not self._open():
            hint = (
                " On macOS, allow camera access for your terminal."
                if sys.platform == "darwin"
                else ""
            )
            raise CameraError(
                f"Could not open camera {index}. It may be busy in another app, blocked by "
                f"privacy settings, or not exist (try --camera 1).{hint}"
            )

    def read(self) -> np.ndarray | None:
        now = time.monotonic()
        if self._cap is None:
            if now >= self._next_retry:
                self._next_retry = now + _RETRY_EVERY_S
                if self._open():
                    log.info("Camera is back.")
                    if self._on_reopen is not None:
                        self._on_reopen()
            return None

        ok, frame = self._cap.read()
        if ok:
            self._failing_since = None
            return frame
        if self._failing_since is None:
            self._failing_since = now
        elif now - self._failing_since > _GIVE_UP_AFTER_S:
            log.warning("Camera stopped sending frames. Retrying every %.0f s.", _RETRY_EVERY_S)
            self.close()
            self._failing_since = None
            self._next_retry = now + _RETRY_EVERY_S
        return None

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _open(self) -> bool:
        # Windows: Media Foundation first, DirectShow as a fallback. A backend only counts
        # once it delivers a frame: some webcams open fine in MSMF but never stream.
        backends = (cv2.CAP_MSMF, cv2.CAP_DSHOW) if sys.platform == "win32" else (cv2.CAP_ANY,)
        for backend in backends:
            cap = cv2.VideoCapture(self._index, backend)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                if _delivers_a_frame(cap):
                    log.debug("Camera %d opened with %s.", self._index, cap.getBackendName())
                    self._cap = cap
                    return True
            cap.release()
        return False


def _delivers_a_frame(cap: cv2.VideoCapture) -> bool:
    deadline = time.monotonic() + _FIRST_FRAME_TIMEOUT_S
    while time.monotonic() < deadline:
        if cap.read()[0]:
            return True
        time.sleep(0.05)
    return False
