"""All tunable settings in one place."""

from dataclasses import dataclass


@dataclass
class Settings:
    # Camera
    camera_index: int = 0  # which webcam to use (0 = default)
    fps: float = 10.0  # frames analyzed per second; lower uses less CPU

    # Calibration: learns how you normally look at your screen
    calibration_frames: int = 20  # frames with a face needed for a baseline
    calibration_max_spread_deg: float = 8.0  # start over if your head moved more than this
    drift_time_s: float = 120.0  # how fast the baseline follows slow posture changes
    drift_max_score: float = 0.3  # only frames this close to the baseline move it
    auto_recalibrate_s: float = 60.0  # looking far above the baseline this long: recalibrate

    # Looking-down score: 1.0 or more means "looking down"
    pitch_threshold_deg: float = 15.0  # head tilt that alone counts as looking down
    eye_threshold: float = 0.4  # eye-down change that alone counts as looking down

    # Timing
    trigger_s: float = 10.0  # looking down this long earns a roast
    release_s: float = 1.0  # shorter breaks don't end a streak
    cooldown_s: float = 30.0  # minimum time between roasts
    face_lost_hold_s: float = 5.0  # a lost face (or no frames) keeps a streak alive this long

    # Output
    preview: bool = False  # show the camera window with debug info
    sound: bool = True  # beep with each roast
