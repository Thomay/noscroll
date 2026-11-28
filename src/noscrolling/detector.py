"""Face analysis: head pitch and eye direction from a webcam frame.

Uses MediaPipe's Face Landmarker. The model ships inside the package.
"""

import math
import os
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from importlib.resources import files
from typing import Self

import cv2
import mediapipe as mp
import numpy as np

_vision = mp.tasks.vision


@dataclass(frozen=True)
class FaceReading:
    """Signals from one frame. Angles are in degrees."""

    pitch_deg: float  # head tilt; positive = facing down
    yaw_deg: float  # head turn left/right
    eye_down: float  # eyes looking down (+) or up (-), roughly -1..1
    blink: float  # 0 = eyes open, 1 = closed


def matrix_to_angles(matrix: np.ndarray) -> tuple[float, float, float]:
    """Return (pitch, yaw, roll) in degrees from MediaPipe's 4x4 face pose matrix.

    Only ratios of the rotation part are used, so the matrix's scale cancels out.
    Pitch is positive when the face turns down.
    """
    m = np.asarray(matrix, dtype=float)
    if not np.allclose(m[3], (0, 0, 0, 1)):  # guard against a transposed layout
        m = m.T
    r = m[:3, :3]
    pitch = math.atan2(r[2, 1], r[2, 2])
    yaw = math.atan2(-r[2, 0], math.hypot(r[2, 1], r[2, 2]))
    roll = math.atan2(r[1, 0], r[0, 0])
    return math.degrees(pitch), math.degrees(yaw), math.degrees(roll)


class FaceAnalyzer:
    """Finds one face per frame and turns it into a FaceReading. Use it with `with`."""

    def __init__(self) -> None:
        model = files("noscrolling").joinpath("models/face_landmarker.task").read_bytes()
        options = _vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_buffer=model),
            running_mode=_vision.RunningMode.VIDEO,
            num_faces=1,
            output_face_blendshapes=True,
            output_facial_transformation_matrixes=True,
        )
        with _quiet_native_stderr():
            self._landmarker = _vision.FaceLandmarker.create_from_options(options)
        self._last_ts_ms = 0

    def analyze(self, frame_bgr: np.ndarray) -> FaceReading | None:
        """Return the reading for one BGR camera frame, or None if no face is found."""
        # VIDEO mode needs strictly increasing timestamps; perf_counter has fine resolution.
        ts_ms = max(self._last_ts_ms + 1, int(time.perf_counter() * 1000))
        self._last_ts_ms = ts_ms
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        result = self._landmarker.detect_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts_ms
        )
        if not result.face_landmarks:
            return None

        pitch, yaw, _ = matrix_to_angles(result.facial_transformation_matrixes[0])
        scores = {c.category_name: c.score for c in result.face_blendshapes[0]}
        return FaceReading(
            pitch_deg=pitch,
            yaw_deg=yaw,
            eye_down=_both_eyes(scores, "eyeLookDown") - _both_eyes(scores, "eyeLookUp"),
            blink=_both_eyes(scores, "eyeBlink"),
        )

    def close(self) -> None:
        self._landmarker.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def _both_eyes(scores: dict[str, float], name: str) -> float:
    """Average a left/right blendshape pair, e.g. eyeBlinkLeft and eyeBlinkRight."""
    return (scores[name + "Left"] + scores[name + "Right"]) / 2


@contextmanager
def _quiet_native_stderr() -> Iterator[None]:
    """Hide MediaPipe's startup log lines, which native code writes straight to stderr.

    Skipped on Windows: the MediaPipe DLL keeps its own copy of the stderr handle, and
    restoring ours afterwards would close it under the DLL's feet.
    """
    if sys.platform == "win32":
        yield
        return
    try:
        saved = os.dup(2)
    except OSError:  # no usable stderr (e.g. pythonw)
        yield
        return
    if sys.stderr is not None:
        sys.stderr.flush()
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 2)
    try:
        yield
    finally:
        os.dup2(saved, 2)
        os.close(devnull)
        os.close(saved)
