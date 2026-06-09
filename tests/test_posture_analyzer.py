import os
import sys
import unittest

APP_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "app")
sys.path.insert(0, APP_DIR)

from posture_analyzer import (
    _average_point,
    analyze_head_dropped,
    analyze_head_forward_depth,
    analyze_head_not_centered,
    analyze_posture,
    analyze_shoulder_tilt,
)


def make_landmarks(
    nose=(200, 80),
    left_ear=(170, 80),
    right_ear=(230, 80),
    left_shoulder=(100, 220),
    right_shoulder=(300, 220),
    z_values=None,
):
    points = {
        "NOSE": nose,
        "LEFT_EAR": left_ear,
        "RIGHT_EAR": right_ear,
        "LEFT_SHOULDER": left_shoulder,
        "RIGHT_SHOULDER": right_shoulder,
    }
    landmarks = {
        name: {"x": x, "y": y, "z": 0.0, "visibility": 1.0}
        for name, (x, y) in points.items()
    }
    if z_values:
        for name, z in z_values.items():
            landmarks[name]["z"] = z
    return landmarks


class PostureAnalyzerTest(unittest.TestCase):
    def test_average_point_calculates_xyz_mean(self):
        average = _average_point(
            {"x": 0.0, "y": 3.0, "z": -0.3},
            {"x": 3.0, "y": 6.0, "z": 0.0},
            {"x": 6.0, "y": 9.0, "z": 0.3},
        )

        self.assertEqual(average, {"x": 3.0, "y": 6.0, "z": 0.0})

    def test_centered_front_posture_is_good(self):
        status, issues, metrics = analyze_posture(make_landmarks())

        self.assertEqual(status, "GOOD")
        self.assertEqual(issues, [])
        self.assertEqual(len(metrics), 4)

    def test_each_bad_posture_type_has_one_analyzer(self):
        landmarks = make_landmarks()

        shoulder_metrics, _ = analyze_shoulder_tilt(landmarks)
        head_metrics, _ = analyze_head_not_centered(landmarks)
        dropped_metrics, _ = analyze_head_dropped(landmarks)
        depth_metrics, _ = analyze_head_forward_depth(landmarks)

        self.assertEqual(set(shoulder_metrics), {"shoulder_tilt_deg"})
        self.assertEqual(set(head_metrics), {"head_center_offset"})
        self.assertEqual(set(dropped_metrics), {"head_height_ratio"})
        self.assertEqual(set(depth_metrics), {"head_depth_offset"})

    def test_mirrored_shoulder_order_does_not_create_tilt(self):
        landmarks = make_landmarks(
            left_shoulder=(300, 220),
            right_shoulder=(100, 220),
        )

        metrics, issues = analyze_shoulder_tilt(landmarks)

        self.assertEqual(issues, [])
        self.assertLess(metrics["shoulder_tilt_deg"], 1.0)

    def test_head_offset_is_bad_posture(self):
        landmarks = make_landmarks(
            nose=(245, 80),
            left_ear=(215, 80),
            right_ear=(275, 80),
        )

        metrics, issues = analyze_head_not_centered(landmarks)

        self.assertIn("head_center_offset", metrics)
        self.assertTrue(any("Head position changed" in issue for issue in issues))

    def test_missing_required_body_part_is_partial(self):
        landmarks = make_landmarks()
        landmarks["LEFT_EAR"]["visibility"] = 0.0

        status, issues, metrics = analyze_posture(landmarks)

        self.assertEqual(status, "PARTIAL")
        self.assertEqual(issues, [])
        self.assertNotIn("head_center_offset", metrics)

    def test_missing_landmarks_are_partial_even_if_an_issue_is_detected(self):
        landmarks = make_landmarks(left_shoulder=(100, 200), right_shoulder=(300, 250))
        landmarks["LEFT_EAR"]["visibility"] = 0.0

        status, issues, _ = analyze_posture(landmarks)

        self.assertEqual(status, "PARTIAL")
        self.assertTrue(any("Shoulder tilt" in issue for issue in issues))

    def test_calibrated_posture_is_used_as_baseline(self):
        calibrated_landmarks = make_landmarks(
            left_shoulder=(100, 180),
            right_shoulder=(300, 230),
        )
        raw_status, _, baseline = analyze_posture(calibrated_landmarks)

        status, issues, _ = analyze_posture(
            calibrated_landmarks,
            baseline=baseline,
        )

        self.assertEqual(raw_status, "BAD_POSTURE")
        self.assertEqual(status, "GOOD")
        self.assertEqual(issues, [])

    def test_signed_head_offset_detects_direction_change(self):
        left_metrics, _ = analyze_head_not_centered(
            make_landmarks(
                nose=(150, 80),
                left_ear=(120, 80),
                right_ear=(180, 80),
            )
        )
        right_metrics, _ = analyze_head_not_centered(
            make_landmarks(
                nose=(250, 80),
                left_ear=(220, 80),
                right_ear=(280, 80),
            )
        )

        self.assertLess(left_metrics["head_center_offset"], 0)
        self.assertGreater(right_metrics["head_center_offset"], 0)

    def test_head_dropped_is_detected_against_baseline(self):
        baseline_landmarks = make_landmarks()
        _, _, baseline = analyze_posture(baseline_landmarks)
        dropped_landmarks = make_landmarks(
            nose=(200, 125),
            left_ear=(170, 125),
            right_ear=(230, 125),
        )

        status, issues, _ = analyze_posture(dropped_landmarks, baseline=baseline)

        self.assertEqual(status, "BAD_POSTURE")
        self.assertTrue(any("Head dropped" in issue for issue in issues))

    def test_head_forward_depth_is_detected_against_baseline(self):
        baseline_landmarks = make_landmarks()
        _, _, baseline = analyze_posture(baseline_landmarks)
        forward_landmarks = make_landmarks(
            z_values={
                "NOSE": -0.20,
                "LEFT_EAR": -0.20,
                "RIGHT_EAR": -0.20,
                "LEFT_SHOULDER": 0.0,
                "RIGHT_SHOULDER": 0.0,
            }
        )

        status, issues, _ = analyze_posture(forward_landmarks, baseline=baseline)

        self.assertEqual(status, "BAD_POSTURE")
        self.assertTrue(any("Head moved forward" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()
