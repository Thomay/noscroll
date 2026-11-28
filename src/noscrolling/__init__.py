"""noscrolling: detect when you look down at your phone and roast you for it."""

import os
from importlib.metadata import PackageNotFoundError, version

# Must be set before cv2 is imported:
# - the Windows camera backend (MSMF) opens much faster without hardware transforms;
# - OpenCV's own warnings are noise here, noscrolling logs clearer messages.
os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")

try:
    __version__ = version("noscrolling")
except PackageNotFoundError:  # source checkout that isn't installed
    __version__ = "0+unknown"
