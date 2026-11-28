import math

import numpy as np
import pytest

from noscrolling.detector import FaceAnalyzer, matrix_to_angles


def rotation(pitch_deg: float = 0.0, yaw_deg: float = 0.0) -> np.ndarray:
    """4x4 pose matrix: yaw (about Y) applied after pitch (about X)."""
    p, y = math.radians(pitch_deg), math.radians(yaw_deg)
    rx = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    m = np.eye(4)
    m[:3, :3] = ry @ rx
    m[:3, 3] = (0.0, 20.0, -60.0)
    return m


def test_doc_sample_matrix_faces_slightly_down() -> None:
    # Sample result from the MediaPipe Face Landmarker docs.
    sample = np.array(
        [
            [0.9992, -0.0123, 0.0391, -0.3708],
            [0.0166, 0.9935, -0.1128, 22.7720],
            [-0.0375, 0.1133, 0.9928, -65.1204],
            [0.0, 0.0, 0.0, 1.0],
        ]
    )
    pitch, _, _ = matrix_to_angles(sample)
    assert pitch == pytest.approx(6.5, abs=0.1)


def test_pitch_and_yaw_are_separated() -> None:
    pitch, yaw, roll = matrix_to_angles(rotation(pitch_deg=20, yaw_deg=15))
    assert (pitch, yaw, roll) == pytest.approx((20, 15, 0), abs=1e-6)


def test_scale_cancels_out() -> None:
    m = rotation(pitch_deg=-12)
    m[:3, :3] *= 1.7
    assert matrix_to_angles(m)[0] == pytest.approx(-12, abs=1e-6)


def test_transposed_matrix_gives_same_angles() -> None:
    m = rotation(pitch_deg=25, yaw_deg=-10)
    assert matrix_to_angles(m.T) == pytest.approx(matrix_to_angles(m), abs=1e-6)


def test_blank_frame_has_no_face() -> None:
    with FaceAnalyzer() as analyzer:
        assert analyzer.analyze(np.zeros((480, 640, 3), np.uint8)) is None
