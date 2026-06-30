import numpy as np
from config import (
    HEAD_CENTER_OFFSET_THRESHOLD,
    HEAD_DROP_THRESHOLD,
    HEAD_FORWARD_DEPTH_THRESHOLD,
    SHOULDER_TILT_THRESHOLD,
    VISIBILITY_THRESHOLD,
)


# Kiểm tra visibility
def _visible(lm, *names, threshold=VISIBILITY_THRESHOLD):
    return all(lm.get(name, {}).get("visibility", 0) > threshold for name in names)


def _setting(settings, name, default):
    if settings is None:
        return default
    return settings.get(name, default)


# Tính toán các chỉ số
def _midpoint(a, b):
    return {
        "x": (a["x"] + b["x"]) / 2.0,
        "y": (a["y"] + b["y"]) / 2.0,
    }


def _average_point(*points):
    return {
        "x": float(np.mean([point["x"] for point in points])),
        "y": float(np.mean([point["y"] for point in points])),
        "z": float(np.mean([point["z"] for point in points])),
    }


def _distance(a, b):
    return float(np.hypot(a["x"] - b["x"], a["y"] - b["y"]))


def _angle_from_horizontal(a, b):
    dy = b["y"] - a["y"]
    dx = abs(b["x"] - a["x"]) + 1e-6
    return float(np.degrees(np.arctan2(dy, dx)))


# Các tư thế sai 
# Vai nghiêng 
def analyze_shoulder_tilt(lm, baseline=None, settings=None):
    visibility_threshold = _setting(settings, "VISIBILITY_THRESHOLD", VISIBILITY_THRESHOLD)
    tilt_threshold = _setting(
        settings,
        "SHOULDER_TILT_THRESHOLD",
        SHOULDER_TILT_THRESHOLD,
    )

    if not _visible(
        lm,
        "LEFT_SHOULDER",
        "RIGHT_SHOULDER",
        threshold=visibility_threshold,
    ):
        return {}, []

    left_shoulder = lm["LEFT_SHOULDER"]
    right_shoulder = lm["RIGHT_SHOULDER"]
    tilt = _angle_from_horizontal(left_shoulder, right_shoulder)
    reference = baseline.get("shoulder_tilt_deg", 0.0) if baseline else 0.0 #lay baseline
    delta = abs(tilt - reference)
    issues = []

    if delta > tilt_threshold:
        issues.append(f"Shoulder tilt changed ({delta:.1f} deg)")

    return {"shoulder_tilt_deg": tilt}, issues


# Đầu nghiêng 
def analyze_head_not_centered(lm, baseline=None, settings=None):
    visibility_threshold = _setting(settings, "VISIBILITY_THRESHOLD", VISIBILITY_THRESHOLD)
    offset_threshold = _setting(
        settings,
        "HEAD_CENTER_OFFSET_THRESHOLD",
        HEAD_CENTER_OFFSET_THRESHOLD,
    )
    required = (
        "NOSE",
        "LEFT_EAR",
        "RIGHT_EAR",
        "LEFT_SHOULDER",
        "RIGHT_SHOULDER",
    )
    if not _visible(lm, *required, threshold=visibility_threshold):
        return {}, []

    left_shoulder = lm["LEFT_SHOULDER"]
    right_shoulder = lm["RIGHT_SHOULDER"]
    shoulder_mid = _midpoint(left_shoulder, right_shoulder)
    shoulder_width = _distance(left_shoulder, right_shoulder) + 1e-6
    head_mid = _average_point(lm["NOSE"], lm["LEFT_EAR"], lm["RIGHT_EAR"])
    offset = float(
        (head_mid["x"] - shoulder_mid["x"]) / shoulder_width
    )
    reference = baseline.get("head_center_offset", 0.0) if baseline else 0.0
    delta = abs(offset - reference)
    issues = []

    if delta > offset_threshold:
        issues.append(f"Head position changed ({delta:.2f})")

    return {"head_center_offset": offset}, issues


# Đầu cúi thấp
def analyze_head_dropped(lm, baseline=None, settings=None):
    visibility_threshold = _setting(settings, "VISIBILITY_THRESHOLD", VISIBILITY_THRESHOLD)
    drop_threshold = _setting(settings, "HEAD_DROP_THRESHOLD", HEAD_DROP_THRESHOLD)
    required = (
        "NOSE",
        "LEFT_EAR",
        "RIGHT_EAR",
        "LEFT_SHOULDER",
        "RIGHT_SHOULDER",
    )
    if not _visible(lm, *required, threshold=visibility_threshold):
        return {}, []

    left_shoulder = lm["LEFT_SHOULDER"]
    right_shoulder = lm["RIGHT_SHOULDER"]
    shoulder_mid = _midpoint(left_shoulder, right_shoulder)
    shoulder_width = _distance(left_shoulder, right_shoulder) + 1e-6
    head_mid = _average_point(lm["NOSE"], lm["LEFT_EAR"], lm["RIGHT_EAR"])
    height_ratio = float((shoulder_mid["y"] - head_mid["y"]) / shoulder_width)
    issues = []

    if baseline and "head_height_ratio" in baseline:
        dropped_delta = baseline["head_height_ratio"] - height_ratio
        if dropped_delta > drop_threshold:
            issues.append(f"Head dropped ({dropped_delta:.2f})")

    return {"head_height_ratio": height_ratio}, issues


# Đầu ưỡn ra trước 
def analyze_head_forward_depth(lm, baseline=None, settings=None):
    visibility_threshold = _setting(settings, "VISIBILITY_THRESHOLD", VISIBILITY_THRESHOLD)
    forward_threshold = _setting(
        settings,
        "HEAD_FORWARD_DEPTH_THRESHOLD",
        HEAD_FORWARD_DEPTH_THRESHOLD,
    )
    required = (
        "NOSE",
        "LEFT_EAR",
        "RIGHT_EAR",
        "LEFT_SHOULDER",
        "RIGHT_SHOULDER",
    )
    if not _visible(lm, *required, threshold=visibility_threshold):
        return {}, []

    head_mid = _average_point(lm["NOSE"], lm["LEFT_EAR"], lm["RIGHT_EAR"])
    shoulder_mid = _average_point(lm["LEFT_SHOULDER"], lm["RIGHT_SHOULDER"])
    depth_offset = head_mid["z"] - shoulder_mid["z"]
    issues = []

    if baseline and "head_depth_offset" in baseline:
        forward_delta = baseline["head_depth_offset"] - depth_offset
        if forward_delta > forward_threshold:
            issues.append(f"Head moved forward ({forward_delta:.2f})")

    return {"head_depth_offset": depth_offset}, issues


POSTURE_ANALYZERS = (
    analyze_shoulder_tilt,
    analyze_head_not_centered,
    analyze_head_dropped,
    analyze_head_forward_depth,
)

# Phân loại
def analyze_posture(lm, baseline=None, settings=None):
    metrics = {}
    issues = []
    all_analyzers_available = True

    for analyzer in POSTURE_ANALYZERS:
        analyzer_metrics, analyzer_issues = analyzer(lm, baseline, settings)
        if not analyzer_metrics:
            all_analyzers_available = False

        metrics.update(analyzer_metrics)
        issues.extend(analyzer_issues)

    if not all_analyzers_available:
        return "PARTIAL", issues, metrics
    if issues:
        return "BAD_POSTURE", issues, metrics
    return "GOOD", issues, metrics
