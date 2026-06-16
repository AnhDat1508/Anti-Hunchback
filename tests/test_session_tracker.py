import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone

APP_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "app")
sys.path.insert(0, APP_DIR)

from session_tracker import SessionTracker


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def fixed_wall_clock():
    return datetime(2026, 1, 1, tzinfo=timezone.utc)


class SessionTrackerTest(unittest.TestCase):
    def test_tracks_good_bad_time_and_saves_history(self):
        clock = FakeClock()
        with tempfile.TemporaryDirectory() as temp_dir:
            history_path = os.path.join(temp_dir, "session_history.json")
            tracker = SessionTracker(
                history_path=history_path,
                clock=clock,
                wall_clock=fixed_wall_clock,
            )

            tracker.update("GOOD")
            clock.advance(2.0)
            tracker.update("BAD_POSTURE", alert={"alert_count": 1})
            clock.advance(3.0)
            summary = tracker.finish()

            self.assertEqual(summary["duration_seconds"], 5.0)
            self.assertEqual(summary["good_posture_seconds"], 2.0)
            self.assertEqual(summary["bad_posture_seconds"], 3.0)
            self.assertEqual(summary["good_ratio"], 0.4)
            self.assertEqual(summary["bad_ratio"], 0.6)
            self.assertEqual(summary["alert_count"], 1)

            with open(history_path, "r", encoding="utf-8") as f:
                history = json.load(f)

            self.assertEqual(len(history), 1)
            self.assertEqual(history[0], summary)

    def test_non_posture_status_is_not_counted_in_good_bad_ratio(self):
        clock = FakeClock()
        with tempfile.TemporaryDirectory() as temp_dir:
            tracker = SessionTracker(
                history_path=os.path.join(temp_dir, "session_history.json"),
                clock=clock,
                wall_clock=fixed_wall_clock,
            )

            tracker.update("CALIBRATING")
            clock.advance(2.0)
            tracker.update("GOOD")
            clock.advance(3.0)
            summary = tracker.finish()

            self.assertEqual(summary["duration_seconds"], 5.0)
            self.assertEqual(summary["classified_seconds"], 3.0)
            self.assertEqual(summary["good_ratio"], 1.0)
            self.assertEqual(summary["bad_ratio"], 0.0)
            self.assertEqual(summary["status_durations"]["CALIBRATING"], 2.0)

    def test_finish_is_idempotent(self):
        clock = FakeClock()
        with tempfile.TemporaryDirectory() as temp_dir:
            history_path = os.path.join(temp_dir, "session_history.json")
            tracker = SessionTracker(
                history_path=history_path,
                clock=clock,
                wall_clock=fixed_wall_clock,
            )

            tracker.update("GOOD")
            clock.advance(1.0)
            first = tracker.finish()
            second = tracker.finish()

            with open(history_path, "r", encoding="utf-8") as f:
                history = json.load(f)

            self.assertEqual(first, second)
            self.assertEqual(len(history), 1)


if __name__ == "__main__":
    unittest.main()
