import os
import sys
import unittest

APP_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "app")
sys.path.insert(0, APP_DIR)

from alert import AlertManager


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class AlertManagerTest(unittest.TestCase):
    def test_alerts_after_bad_posture_duration(self):
        clock = FakeClock()
        notifications = []
        manager = AlertManager(
            bad_after=5.0,
            repeat_after=10.0,
            on_alert=notifications.append,
            clock=clock,
        )

        first = manager.update("BAD_POSTURE")
        clock.advance(5.0)
        second = manager.update("BAD_POSTURE")

        self.assertFalse(first["active"])
        self.assertEqual(first["phase"], "WAITING")
        self.assertEqual(first["next_alert_in"], 5.0)
        self.assertTrue(second["active"])
        self.assertTrue(second["just_alerted"])
        self.assertEqual(second["phase"], "COOLDOWN")
        self.assertEqual(second["next_alert_in"], 10.0)
        self.assertEqual(second["alert_count"], 1)
        self.assertEqual(len(notifications), 1)

    def test_alert_respects_repeat_cooldown(self):
        clock = FakeClock()
        notifications = []
        manager = AlertManager(
            bad_after=5.0,
            repeat_after=10.0,
            on_alert=notifications.append,
            clock=clock,
        )

        manager.update("BAD_POSTURE")
        clock.advance(5.0)
        manager.update("BAD_POSTURE")
        clock.advance(5.0)
        during_cooldown = manager.update("BAD_POSTURE")
        clock.advance(5.0)
        repeated = manager.update("BAD_POSTURE")

        self.assertFalse(during_cooldown["just_alerted"])
        self.assertEqual(during_cooldown["next_alert_in"], 5.0)
        self.assertTrue(repeated["just_alerted"])
        self.assertEqual(repeated["next_alert_in"], 10.0)
        self.assertEqual(len(notifications), 2)

    def test_good_or_partial_posture_resets_timer(self):
        clock = FakeClock()
        manager = AlertManager(on_alert=None, clock=clock)

        manager.update("BAD_POSTURE")
        clock.advance(4.0)
        manager.update("PARTIAL")
        clock.advance(4.0)
        result = manager.update("BAD_POSTURE")

        self.assertFalse(result["active"])
        self.assertEqual(result["bad_elapsed"], 0.0)
        self.assertEqual(result["phase"], "WAITING")
        self.assertEqual(result["next_alert_in"], 5.0)


if __name__ == "__main__":
    unittest.main()
