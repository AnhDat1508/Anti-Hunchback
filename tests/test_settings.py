import json
import os
import sys
import tempfile
import unittest

APP_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "app")
sys.path.insert(0, APP_DIR)

from settings import DEFAULT_SETTINGS, ensure_settings_file, load_settings


class SettingsTest(unittest.TestCase):
    def test_loads_defaults_when_settings_file_is_missing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "settings.json")

            settings = load_settings(path)

            self.assertEqual(settings, DEFAULT_SETTINGS)

    def test_user_settings_override_defaults(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "settings.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "CAMERA_INDEX": 2,
                        "ALERT_AFTER_SECONDS": 3.0,
                        "SOUND_ALERT_VOLUME": 0.1,
                        "UNKNOWN_SETTING": "ignored",
                    },
                    f,
                )

            settings = load_settings(path)

            self.assertEqual(settings["CAMERA_INDEX"], 2)
            self.assertEqual(settings["ALERT_AFTER_SECONDS"], 3.0)
            self.assertNotIn("SOUND_ALERT_VOLUME", settings)
            self.assertNotIn("UNKNOWN_SETTING", settings)

    def test_ensure_settings_file_creates_default_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = os.path.join(temp_dir, "settings.json")

            ensure_settings_file(path)

            self.assertTrue(os.path.exists(path))
            with open(path, "r", encoding="utf-8") as f:
                saved_settings = json.load(f)
            self.assertEqual(saved_settings, DEFAULT_SETTINGS)


if __name__ == "__main__":
    unittest.main()
