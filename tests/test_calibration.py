import os
import sys
import unittest

APP_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "app")
sys.path.insert(0, APP_DIR)

from calibration import CalibrationManager


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def make_metrics(value):
    return {
        "shoulder_tilt_deg": value,
        "head_center_offset": value,
        "head_height_ratio": value,
        "head_depth_offset": value,
    }


class CalibrationManagerTest(unittest.TestCase):
    def test_builds_median_baseline_after_duration(self):
        clock = FakeClock()
        calibration = CalibrationManager(duration=5.0, min_samples=3, clock=clock)
        calibration.start()

        calibration.update(make_metrics(1.0), is_complete_frame=True)
        calibration.update(make_metrics(2.0), is_complete_frame=True)
        calibration.update(make_metrics(100.0), is_complete_frame=True)
        clock.advance(5.0)
        baseline = calibration.update(make_metrics(2.0), is_complete_frame=True)

        self.assertFalse(calibration.is_calibrating())
        self.assertEqual(baseline["shoulder_tilt_deg"], 2.0)
        self.assertEqual(baseline["head_center_offset"], 2.0)

    def test_ignores_incomplete_frames(self):
        clock = FakeClock()
        calibration = CalibrationManager(duration=1.0, min_samples=1, clock=clock)
        calibration.start()
        clock.advance(1.0)

        baseline = calibration.update(
            {"shoulder_tilt_deg": 1.0},
            is_complete_frame=False,
        )

        self.assertIsNone(baseline)
        self.assertTrue(calibration.is_calibrating())
        self.assertEqual(calibration.sample_count(), 0)

    def test_timer_starts_only_after_first_complete_frame(self):
        clock = FakeClock()
        calibration = CalibrationManager(duration=5.0, min_samples=1, clock=clock)
        calibration.start()
        clock.advance(10.0)

        calibration.update({}, is_complete_frame=False)
        baseline = calibration.update(make_metrics(1.0), is_complete_frame=True)

        self.assertIsNone(baseline)
        self.assertEqual(calibration.elapsed(), 0.0)
        self.assertEqual(calibration.remaining(), 5.0)

        clock.advance(5.0)
        baseline = calibration.update(make_metrics(1.0), is_complete_frame=True)

        self.assertIsNotNone(baseline)

    def test_incomplete_frame_resets_timer_and_samples(self):
        clock = FakeClock()
        calibration = CalibrationManager(duration=5.0, min_samples=2, clock=clock)
        calibration.start()

        calibration.update(make_metrics(1.0), is_complete_frame=True)
        clock.advance(4.0)
        calibration.update(make_metrics(2.0), is_complete_frame=True)
        calibration.update({}, is_complete_frame=False)

        self.assertFalse(calibration.is_collecting())
        self.assertEqual(calibration.elapsed(), 0.0)
        self.assertEqual(calibration.sample_count(), 0)

    def test_start_resets_existing_baseline(self):
        clock = FakeClock()
        calibration = CalibrationManager(duration=0.0, min_samples=1, clock=clock)
        calibration.start()
        calibration.update(make_metrics(1.0), is_complete_frame=True)

        calibration.start()

        self.assertTrue(calibration.is_calibrating())
        self.assertIsNone(calibration.baseline)
        self.assertEqual(calibration.sample_count(), 0)


if __name__ == "__main__":
    unittest.main()
