import json
import os

from config import (
    ALERT_AFTER_SECONDS,
    ALERT_REPEAT_SECONDS,
    CALIBRATION_DURATION_SECONDS,
    CAMERA_HEIGHT,
    CAMERA_INDEX,
    CAMERA_WIDTH,
    HEAD_CENTER_OFFSET_THRESHOLD,
    HEAD_DROP_THRESHOLD,
    HEAD_FORWARD_DEPTH_THRESHOLD,
    MIN_CALIBRATION_SAMPLES,
    MIRROR_CAMERA,
    MISSING_STATUS_GRACE_SECONDS,
    SHOULDER_TILT_THRESHOLD,
    SOUND_ALERT_DURATION_SECONDS,
    SOUND_ALERT_ENABLED,
    STATUS_DOMINANCE_RATIO,
    STATUS_STABILIZATION_WINDOW_SECONDS,
    VISIBILITY_THRESHOLD,
)


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SETTINGS_PATH = os.path.join(PROJECT_ROOT, "data", "settings.json")

DEFAULT_SETTINGS = {
    "ALERT_AFTER_SECONDS": ALERT_AFTER_SECONDS,
    "ALERT_REPEAT_SECONDS": ALERT_REPEAT_SECONDS,
    "SOUND_ALERT_ENABLED": SOUND_ALERT_ENABLED,
    "SOUND_ALERT_DURATION_SECONDS": SOUND_ALERT_DURATION_SECONDS,
    "STATUS_STABILIZATION_WINDOW_SECONDS": STATUS_STABILIZATION_WINDOW_SECONDS,
    "STATUS_DOMINANCE_RATIO": STATUS_DOMINANCE_RATIO,
    "MISSING_STATUS_GRACE_SECONDS": MISSING_STATUS_GRACE_SECONDS,
    "CALIBRATION_DURATION_SECONDS": CALIBRATION_DURATION_SECONDS,
    "MIN_CALIBRATION_SAMPLES": MIN_CALIBRATION_SAMPLES,
    "CAMERA_INDEX": CAMERA_INDEX,
    "CAMERA_WIDTH": CAMERA_WIDTH,
    "CAMERA_HEIGHT": CAMERA_HEIGHT,
    "MIRROR_CAMERA": MIRROR_CAMERA,
    "VISIBILITY_THRESHOLD": VISIBILITY_THRESHOLD,
    "SHOULDER_TILT_THRESHOLD": SHOULDER_TILT_THRESHOLD,
    "HEAD_CENTER_OFFSET_THRESHOLD": HEAD_CENTER_OFFSET_THRESHOLD,
    "HEAD_DROP_THRESHOLD": HEAD_DROP_THRESHOLD,
    "HEAD_FORWARD_DEPTH_THRESHOLD": HEAD_FORWARD_DEPTH_THRESHOLD,
}


def load_settings(path=DEFAULT_SETTINGS_PATH):
    settings = DEFAULT_SETTINGS.copy()

    if not os.path.exists(path):
        return settings

    with open(path, "r", encoding="utf-8") as f:
        user_settings = json.load(f)

    if not isinstance(user_settings, dict):
        raise ValueError("Settings file must contain a JSON object.")

    for key, value in user_settings.items():
        if key in settings:
            settings[key] = value

    return settings


def save_settings(settings, path=DEFAULT_SETTINGS_PATH):
    normalized = DEFAULT_SETTINGS.copy()
    for key, value in settings.items():
        if key in normalized:
            normalized[key] = value

    settings_dir = os.path.dirname(path)
    if settings_dir:
        os.makedirs(settings_dir, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(normalized, f, indent=2)

    return normalized


def ensure_settings_file(path=DEFAULT_SETTINGS_PATH):
    if not os.path.exists(path):
        save_settings(DEFAULT_SETTINGS, path)
    return path
