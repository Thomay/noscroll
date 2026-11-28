import sys

import cv2
import numpy as np
import pytest

from noscrolling import camera
from noscrolling.camera import Camera, CameraError


class FakeCapture:
    """Stands in for cv2.VideoCapture. `streams` says which backends deliver frames."""

    streams: dict[int, bool] = {}
    opened: list[int] = []

    def __init__(self, index: int, backend: int) -> None:
        self.backend = backend
        FakeCapture.opened.append(backend)

    def isOpened(self) -> bool:  # OpenCV's method names
        return True

    def set(self, *_: object) -> bool:
        return True

    def read(self) -> tuple[bool, np.ndarray | None]:
        if FakeCapture.streams.get(self.backend, False):
            return True, np.zeros((480, 640, 3), np.uint8)
        return False, None

    def getBackendName(self) -> str:
        return str(self.backend)

    def release(self) -> None:
        pass


@pytest.fixture
def fake_windows_camera(monkeypatch: pytest.MonkeyPatch) -> type[FakeCapture]:
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(camera.cv2, "VideoCapture", FakeCapture)
    monkeypatch.setattr(camera, "_FIRST_FRAME_TIMEOUT_S", 0.05)
    FakeCapture.opened = []
    return FakeCapture


def test_falls_back_to_directshow_when_msmf_never_streams(fake_windows_camera) -> None:
    fake_windows_camera.streams = {cv2.CAP_MSMF: False, cv2.CAP_DSHOW: True}
    with Camera(0) as cam:
        assert cam.read() is not None
    assert fake_windows_camera.opened == [cv2.CAP_MSMF, cv2.CAP_DSHOW]


def test_no_working_backend_raises(fake_windows_camera) -> None:
    fake_windows_camera.streams = {}
    with pytest.raises(CameraError):
        Camera(0)
