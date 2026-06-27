import os
import sys
import unittest

APP_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "app")
sys.path.insert(0, APP_DIR)

from posture_stabilizer import PostureStabilizer
from alert import AlertManager


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class PostureStabilizerTest(unittest.TestCase):
    def make_stabilizer(self, clock):
        return PostureStabilizer(
            window_seconds=1.0,
            dominance_ratio=0.7,
            missing_grace_seconds=0.75,
            clock=clock,
        )

    def test_brief_bad_spike_does_not_replace_good_status(self):
        clock = FakeClock()
        stabilizer = self.make_stabilizer(clock)

        self.assertEqual(stabilizer.update("GOOD"), "GOOD")
        for raw_status in ("GOOD", "GOOD", "BAD_POSTURE", "GOOD", "GOOD"):
            clock.advance(0.25)
            result = stabilizer.update(raw_status)

        self.assertEqual(result, "GOOD")

    def test_bad_majority_replaces_good_after_full_window(self):
        clock = FakeClock()
        stabilizer = self.make_stabilizer(clock)
        stabilizer.update("GOOD")

        for _ in range(10):
            clock.advance(0.1)
            result = stabilizer.update("BAD_POSTURE")

        self.assertEqual(result, "BAD_POSTURE")

    def test_camera_like_frame_intervals_do_not_keep_good_forever(self):
        clock = FakeClock()
        stabilizer = self.make_stabilizer(clock)
        stabilizer.update("GOOD")

        result = "GOOD"
        for _ in range(40):
            clock.advance(0.033)
            result = stabilizer.update("BAD_POSTURE")

        self.assertEqual(result, "BAD_POSTURE")

    def test_brief_partial_status_does_not_interrupt_bad_status(self):
        clock = FakeClock()
        stabilizer = self.make_stabilizer(clock)
        stabilizer.update("BAD_POSTURE")

        clock.advance(0.5)
        result = stabilizer.update("PARTIAL")

        self.assertEqual(result, "BAD_POSTURE")

    def test_persistent_missing_status_is_eventually_visible(self):
        clock = FakeClock()
        stabilizer = self.make_stabilizer(clock)
        stabilizer.update("GOOD")

        stabilizer.update("NO_PERSON")
        clock.advance(0.75)
        result = stabilizer.update("NO_PERSON")

        self.assertEqual(result, "NO_PERSON")

    def test_calibrating_status_is_immediate(self):
        clock = FakeClock()
        stabilizer = self.make_stabilizer(clock)
        stabilizer.update("BAD_POSTURE")

        result = stabilizer.update("CALIBRATING")

        self.assertEqual(result, "CALIBRATING")

    def test_brief_raw_good_status_does_not_reset_alert_timer(self):
        clock = FakeClock()
        stabilizer = self.make_stabilizer(clock)
        alert_manager = AlertManager(
            bad_after=5.0,
            repeat_after=10.0,
            on_alert=None,
            clock=clock,
        )

        stable_status = stabilizer.update("BAD_POSTURE")
        alert_manager.update(stable_status)

        for raw_status in (
            "BAD_POSTURE",
            "GOOD",
            "BAD_POSTURE",
            "BAD_POSTURE",
            "BAD_POSTURE",
        ):
            clock.advance(1.0)
            stable_status = stabilizer.update(raw_status)
            alert = alert_manager.update(stable_status)

        self.assertEqual(stable_status, "BAD_POSTURE")
        self.assertTrue(alert["just_alerted"])


if __name__ == "__main__":
    unittest.main()
