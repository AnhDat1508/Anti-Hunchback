import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

os.environ.setdefault(
    "MPLCONFIGDIR",
    os.path.join(tempfile.gettempdir(), "anti_hunchback_matplotlib"),
)

import cv2
from PySide6.QtCore import QFile, QObject, Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDoubleSpinBox,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QSpinBox,
    QWidget,
)

from camera import (
    STATUS_TEXT,
    finish_session,
    make_alert_manager,
    make_calibration_manager,
    make_posture_stabilizer,
)
from pose_detector import PoseDetector
from posture_analyzer import analyze_posture
from resources import resource_path
from settings import ensure_settings_file, load_settings, save_settings
from session_tracker import DEFAULT_HISTORY_PATH, SessionTracker


APP_DIR = Path(__file__).resolve().parent
UI_PATH = resource_path("ui", "main_window.ui")

FRAME_INTERVAL_MS = 50
CAMERA_SETTING_KEYS = ("CAMERA_INDEX", "CAMERA_WIDTH", "CAMERA_HEIGHT")

SECTION_BUTTON_STYLE = """
QPushButton {
    text-align: left;
    padding: 8px 10px;
    font-weight: 700;
    border: 1px solid rgb(90, 90, 90);
    border-radius: 6px;
    background-color: rgb(72, 72, 72);
}
QPushButton:checked {
    background-color: rgb(40, 105, 180);
    border: 1px solid rgb(80, 150, 230);
}
"""

SETTINGS_PAGE_STYLE = """
QWidget {
    background-color: rgb(47, 47, 47);
    border: 1px solid rgb(75, 75, 75);
    border-radius: 6px;
}
"""

STATUS_STYLES = {
    "READY": "color: rgb(90, 90, 90); font-size: 18px; font-weight: 700;",
    "GOOD": "color: rgb(0, 160, 0); font-size: 18px; font-weight: 700;",
    "BAD_POSTURE": "color: rgb(220, 0, 0); font-size: 18px; font-weight: 700;",
    "CALIBRATING": "color: rgb(200, 130, 0); font-size: 18px; font-weight: 700;",
    "PARTIAL": "color: rgb(120, 120, 120); font-size: 18px; font-weight: 700;",
    "NO_PERSON": "color: rgb(120, 120, 120); font-size: 18px; font-weight: 700;",
}


class MainWindowController(QObject):
    SETTING_SECTIONS = (
        ("Calibration", "calibrationSectionButton", "calibrationSettingsPage"),
        ("Alert", "alertSectionButton", "alertSettingsPage"),
        ("Camera", "cameraSectionButton", "cameraSettingsPage"),
        ("Stabilizer", "stabilizerSectionButton", "stabilizerSettingsPage"),
        (
            "Posture Analysis",
            "postureAnalysisSectionButton",
            "postureAnalysisSettingsPage",
        ),
    )

    DOUBLE_SETTINGS = {
        "ALERT_AFTER_SECONDS": "alertAfterSpinBox",
        "ALERT_REPEAT_SECONDS": "alertRepeatSpinBox",
        "SOUND_ALERT_DURATION_SECONDS": "soundDurationSpinBox",
        "CALIBRATION_DURATION_SECONDS": "calibrationDurationSpinBox",
        "STATUS_STABILIZATION_WINDOW_SECONDS": "stabilizationWindowSpinBox",
        "STATUS_DOMINANCE_RATIO": "dominanceRatioSpinBox",
        "MISSING_STATUS_GRACE_SECONDS": "missingGraceSpinBox",
        "SHOULDER_TILT_THRESHOLD": "shoulderTiltThresholdSpinBox",
        "HEAD_CENTER_OFFSET_THRESHOLD": "headCenterOffsetThresholdSpinBox",
        "HEAD_DROP_THRESHOLD": "headDropThresholdSpinBox",
        "HEAD_FORWARD_DEPTH_THRESHOLD": "headForwardDepthThresholdSpinBox",
    }

    INT_SETTINGS = {
        "CAMERA_INDEX": "cameraIndexSpinBox",
        "CAMERA_WIDTH": "cameraWidthSpinBox",
        "CAMERA_HEIGHT": "cameraHeightSpinBox",
    }

    BOOL_SETTINGS = {
        "SOUND_ALERT_ENABLED": "soundAlertCheckBox",
        "MIRROR_CAMERA": "mirrorCameraCheckBox",
    }

    def __init__(self, start_camera=True):
        super().__init__()
        self.settings_path = ensure_settings_file()
        self.settings = load_settings(self.settings_path)
        self.window = self._load_ui()

        self.camera_label = self._find("cameraLabel", QLabel)
        self.status_label = self._find("statusLabel", QLabel)
        self.start_calibration_button = self._find(
            "startCalibrationButton",
            QPushButton,
        )
        self.recalibrate_button = self._find("recalibrateButton", QPushButton)
        self.stop_tracking_button = self._find("stopTrackingButton", QPushButton)
        self.view_history_button = self._find("viewHistoryButton", QPushButton)
        self.save_settings_button = self._find("saveSettingsButton", QPushButton)
        self.quit_button = self._find("quitButton", QPushButton)
        self.details_label = self._find("detailsLabel", QLabel)
        self.history_path = DEFAULT_HISTORY_PATH
        self.history_dialog = None

        self.cap = None
        self.detector = None
        self.alert_manager = None
        self.calibration = None
        self.posture_stabilizer = None
        self.session_tracker = None
        self.timer = QTimer(self)
        self.timer.setInterval(FRAME_INTERVAL_MS)
        self.timer.timeout.connect(self.process_frame)
        self.setting_sections = {}
        self.open_setting_section = None

        self._reset_runtime_state(finish_current_session=False)
        self._setup_setting_sections()
        self._load_settings_into_form()
        self._connect_signals()
        self._show_message(f"Loaded settings from {self.settings_path}")

        if start_camera:
            QTimer.singleShot(100, self.start_camera)

    def _load_ui(self):
        ui_file = QFile(str(UI_PATH))
        if not ui_file.open(QFile.ReadOnly):
            raise RuntimeError(f"Could not open UI file: {UI_PATH}")

        try:
            loader = QUiLoader()
            window = loader.load(ui_file)
        finally:
            ui_file.close()

        if window is None:
            raise RuntimeError(f"Could not load UI file: {UI_PATH}")

        return window

    def _find(self, object_name, widget_class):
        widget = self.window.findChild(widget_class, object_name)
        if widget is None:
            raise RuntimeError(
                f"Missing widget '{object_name}' in {UI_PATH.name}."
            )
        return widget

    def _load_settings_into_form(self):
        for key, object_name in self.DOUBLE_SETTINGS.items():
            self._find(object_name, QDoubleSpinBox).setValue(float(self.settings[key]))

        for key, object_name in self.INT_SETTINGS.items():
            self._find(object_name, QSpinBox).setValue(int(self.settings[key]))

        for key, object_name in self.BOOL_SETTINGS.items():
            self._find(object_name, QCheckBox).setChecked(bool(self.settings[key]))

    def _setup_setting_sections(self):
        for title, button_name, page_name in self.SETTING_SECTIONS:
            button = self._find(button_name, QPushButton)
            page = self._find(page_name, QWidget)
            button.setStyleSheet(SECTION_BUTTON_STYLE)
            page.setStyleSheet(SETTINGS_PAGE_STYLE)
            page.setVisible(False)
            button.setChecked(False)
            button.clicked.connect(
                lambda checked=False, section_title=title:
                self.toggle_setting_section(section_title)
            )
            self.setting_sections[title] = {
                "button": button,
                "page": page,
            }

        self._refresh_setting_sections()

    def toggle_setting_section(self, title):
        if self.open_setting_section == title:
            self.open_setting_section = None
        else:
            self.open_setting_section = title

        self._refresh_setting_sections()

    def _refresh_setting_sections(self):
        for title, section in self.setting_sections.items():
            is_open = title == self.open_setting_section
            arrow = "▼" if is_open else "▶"
            section["button"].setText(f"{arrow} {title}")
            section["button"].setChecked(is_open)
            section["page"].setVisible(is_open)

    def _read_settings_from_form(self):
        updated_settings = self.settings.copy()

        for key, object_name in self.DOUBLE_SETTINGS.items():
            updated_settings[key] = self._find(object_name, QDoubleSpinBox).value()

        for key, object_name in self.INT_SETTINGS.items():
            updated_settings[key] = self._find(object_name, QSpinBox).value()

        for key, object_name in self.BOOL_SETTINGS.items():
            updated_settings[key] = self._find(object_name, QCheckBox).isChecked()

        return updated_settings

    def _connect_signals(self):
        self.save_settings_button.clicked.connect(self.save_current_settings)
        self.quit_button.clicked.connect(self.window.close)
        self.start_calibration_button.clicked.connect(self.start_calibration)
        self.recalibrate_button.clicked.connect(self.start_calibration)
        self.stop_tracking_button.clicked.connect(self.stop_tracking)
        self.view_history_button.clicked.connect(self.show_session_history)

    def save_current_settings(self):
        old_camera_settings = {
            key: self.settings[key]
            for key in CAMERA_SETTING_KEYS
        }
        self.settings = save_settings(
            self._read_settings_from_form(),
            self.settings_path,
        )
        self.alert_manager = make_alert_manager(self.settings)
        self.posture_stabilizer = make_posture_stabilizer(self.settings)

        new_camera_settings = {
            key: self.settings[key]
            for key in CAMERA_SETTING_KEYS
        }
        if new_camera_settings != old_camera_settings:
            self.restart_camera()
            self._show_message(f"Saved settings and restarted camera.")
        else:
            self._show_message(f"Saved settings to {self.settings_path}")

    def start_camera(self):
        self.stop_camera(close_detector=False)

        self.cap = cv2.VideoCapture(self.settings["CAMERA_INDEX"])
        if not self.cap.isOpened():
            self.cap.release()
            self.cap = None
            self.camera_label.setText(
                f"Cannot open camera index {self.settings['CAMERA_INDEX']}"
            )
            self._set_status("NO_PERSON")
            self._show_message("Cannot open camera. Try another camera index.")
            return

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.settings["CAMERA_WIDTH"])
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.settings["CAMERA_HEIGHT"])

        if self.detector is None:
            try:
                self.detector = PoseDetector()
            except Exception as exc:
                self.stop_camera(close_detector=False)
                self.camera_label.setText(f"Cannot start pose detector:\n{exc}")
                self._set_status("NO_PERSON")
                self._show_message("Cannot start pose detector. See camera panel.")
                return

        self.timer.start()
        self._set_status("READY")
        self._set_details("READY", [], {}, None)
        self._show_message("Camera started. Sit upright, then click Start Calibration.")

    def restart_camera(self):
        self._reset_runtime_state(finish_current_session=True)
        self.start_camera()

    def stop_camera(self, close_detector=True):
        if self.timer.isActive():
            self.timer.stop()

        if self.cap is not None:
            self.cap.release()
            self.cap = None

        if close_detector and self.detector is not None:
            self.detector.close()
            self.detector = None

    def process_frame(self):
        if self.cap is None or self.detector is None:
            return

        ret, frame = self.cap.read()
        if not ret:
            self._show_message("Cannot read frame from camera.")
            return

        if self.settings["MIRROR_CAMERA"]:
            frame = cv2.flip(frame, 1)

        frame, landmarks = self.detector.detect(frame, draw_labels=False)
        status, issues, angles = self._analyze_posture_frame(landmarks)

        tracking_ready = (
            self.calibration.baseline is not None
            and not self.calibration.is_calibrating()
        )

        if tracking_ready:
            raw_status = status
            status = self.posture_stabilizer.update(raw_status)
            if status != raw_status:
                issues = []

            alert = self.alert_manager.update(status)
            if self.session_tracker is not None:
                self.session_tracker.update(status, alert)
        else:
            alert = None

        self._set_status(status)
        self._set_details(status, issues, angles, alert)
        self._show_frame(frame)

    def _analyze_posture_frame(self, landmarks):
        status, issues, angles = "READY", [], {}

        if self.calibration.is_calibrating():
            if landmarks is None:
                self.calibration.update({}, is_complete_frame=False)
                return "CALIBRATING", [], {}

            raw_status, _, angles = analyze_posture(
                landmarks,
                settings=self.settings,
            )
            is_complete_frame = raw_status != "PARTIAL"
            baseline = self.calibration.update(
                angles,
                is_complete_frame=is_complete_frame,
            )

            if baseline is None:
                return "CALIBRATING", [], angles

            self.alert_manager = make_alert_manager(self.settings)
            self.posture_stabilizer = make_posture_stabilizer(self.settings)
            self.session_tracker = SessionTracker()
            self._show_message("Calibration complete. Posture tracking started.")
            return analyze_posture(
                landmarks,
                baseline=baseline,
                settings=self.settings,
            )

        if self.calibration.baseline is not None:
            if landmarks is None:
                return "NO_PERSON", [], {}

            return analyze_posture(
                landmarks,
                baseline=self.calibration.baseline,
                settings=self.settings,
            )

        return status, issues, angles

    def start_calibration(self):
        self.settings = self._read_settings_from_form()
        self._reset_runtime_state(finish_current_session=True)
        self.calibration.start()

        if self.cap is None:
            self.start_camera()

        self._set_status("CALIBRATING")
        self._set_details("CALIBRATING", [], {}, None)
        self._show_message("Calibration started. Sit upright and still.")

    def stop_tracking(self):
        self.session_tracker = finish_session(self.session_tracker)
        self.stop_camera(close_detector=True)
        self.alert_manager = make_alert_manager(self.settings)
        self.calibration = make_calibration_manager(self.settings)
        self.posture_stabilizer = make_posture_stabilizer(self.settings)
        self.camera_label.setPixmap(QPixmap())
        self.camera_label.setText(
            "Tracking stopped.\nClick Start Calibration to restart."
        )
        self._set_status("READY")
        self.details_label.setText(
            "Tracking stopped. Click Start Calibration to restart."
        )
        self._show_message("Tracking stopped. Session saved if one was active.")

    def _reset_runtime_state(self, finish_current_session):
        if finish_current_session:
            self.session_tracker = finish_session(self.session_tracker)
        else:
            self.session_tracker = None

        self.alert_manager = make_alert_manager(self.settings)
        self.calibration = make_calibration_manager(self.settings)
        self.posture_stabilizer = make_posture_stabilizer(self.settings)

    def show_session_history(self):
        try:
            history = self._load_session_history()
        except Exception as exc:
            summary_text = "Could not load session history."
            details_text = str(exc)
        else:
            summary_text, details_text = self._format_session_history(history)

        dialog = QDialog(self.window)
        dialog.setWindowTitle("Session History")
        dialog.resize(720, 520)
        dialog.setStyleSheet(
            "QDialog { background-color: rgb(35, 35, 35); }"
            "QLabel { color: rgb(245, 245, 245); }"
            "QTextEdit {"
            " color: rgb(235, 235, 235);"
            " background-color: rgb(25, 25, 25);"
            " border: 1px solid rgb(90, 90, 90);"
            " border-radius: 6px;"
            " padding: 8px;"
            "}"
            "QPushButton {"
            " color: rgb(245, 245, 245);"
            " background-color: rgb(75, 75, 75);"
            " border: 1px solid rgb(120, 120, 120);"
            " border-radius: 5px;"
            " padding: 7px;"
            "}"
        )

        layout = QVBoxLayout(dialog)
        summary_label = QLabel(summary_text)
        summary_label.setWordWrap(True)
        summary_label.setStyleSheet("font-size: 13px; font-weight: 700;")

        history_text = QTextEdit()
        history_text.setReadOnly(True)
        history_text.setPlainText(details_text)

        close_button = QPushButton("Close")
        close_button.clicked.connect(dialog.close)

        layout.addWidget(summary_label)
        layout.addWidget(history_text)
        layout.addWidget(close_button)

        self.history_dialog = dialog
        dialog.show()

    def _format_session_history(self, history):
        if not history:
            return (
                "No saved sessions yet.",
                "Finish a calibrated session to see history here.",
            )

        total_duration = sum(
            float(session.get("duration_seconds", 0.0))
            for session in history
        )
        total_bad = sum(
            float(session.get("bad_posture_seconds", 0.0))
            for session in history
        )
        total_alerts = sum(
            int(session.get("alert_count", 0))
            for session in history
        )
        summary_text = (
            f"Sessions: {len(history)} | "
            f"Total: {self._format_duration(total_duration)} | "
            f"Bad: {self._format_duration(total_bad)} | "
            f"Alerts: {total_alerts}"
        )

        lines = []
        for index, session in enumerate(reversed(history), start=1):
            started_at = self._format_timestamp(session.get("started_at"))
            duration = self._format_duration(
                session.get("duration_seconds", 0.0)
            )
            good_duration = self._format_duration(
                session.get("good_posture_seconds", 0.0)
            )
            bad_duration = self._format_duration(
                session.get("bad_posture_seconds", 0.0)
            )
            alert_count = int(session.get("alert_count", 0))
            bad_ratio = session.get("bad_ratio")
            if bad_ratio is None:
                bad_percent = "n/a"
            else:
                bad_percent = f"{float(bad_ratio) * 100:.0f}%"

            lines.append(
                f"{index}. {started_at}\n"
                f"   Duration: {duration} | Good: {good_duration} | "
                f"Bad: {bad_duration} ({bad_percent}) | Alerts: {alert_count}"
            )

        return summary_text, "\n\n".join(lines)

    def _load_session_history(self):
        history_path = Path(self.history_path)
        if not history_path.exists():
            return []

        with history_path.open("r", encoding="utf-8") as f:
            content = f.read().strip()

        if not content:
            return []

        history = json.loads(content)
        if not isinstance(history, list):
            raise ValueError("Session history must be a JSON list.")

        return history

    def _format_duration(self, seconds):
        seconds = max(0, int(round(float(seconds))))
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours:
            return f"{hours}h {minutes}m"
        if minutes:
            return f"{minutes}m {seconds}s"
        return f"{seconds}s"

    def _format_timestamp(self, value):
        if not value:
            return "Unknown time"

        try:
            timestamp = datetime.fromisoformat(value)
            return timestamp.strftime("%Y-%m-%d %H:%M")
        except ValueError:
            return str(value)

    def _show_frame(self, frame):
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        height, width, channels = rgb_frame.shape
        bytes_per_line = channels * width

        image = QImage(
            rgb_frame.data,
            width,
            height,
            bytes_per_line,
            QImage.Format_RGB888,
        ).copy()
        pixmap = QPixmap.fromImage(image)
        scaled_pixmap = pixmap.scaled(
            self.camera_label.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self.camera_label.setPixmap(scaled_pixmap)

    def _set_status(self, status):
        status_text = STATUS_TEXT.get(status, status)
        self.status_label.setText(f"Status: {status_text}")
        self.status_label.setStyleSheet(
            STATUS_STYLES.get(
                status,
                "color: rgb(120, 120, 120); font-size: 18px; font-weight: 700;",
            )
        )

    def _set_details(self, status, issues, angles, alert):
        lines = []

        if self.calibration.is_calibrating():
            if self.calibration.is_collecting():
                lines.append(
                    f"Calibration: sit upright and still "
                    f"({self.calibration.remaining():.1f}s left)"
                )
                lines.append(f"Samples: {self.calibration.sample_count()}")
            else:
                lines.append("Calibration: show your head and both shoulders.")
                lines.append(
                    f"Samples: {self.calibration.sample_count()}/"
                    f"{self.calibration.min_samples}"
                )
        elif self.calibration.baseline is None:
            lines.append("Sit upright, then click Start Calibration.")
        elif status == "NO_PERSON":
            lines.append("No person detected. Move back into the camera view.")
        elif status == "PARTIAL":
            lines.append("Show your head and both shoulders clearly.")
        elif status == "GOOD":
            lines.append("Good posture. Keep going.")
        elif status == "BAD_POSTURE":
            lines.append("Bad posture detected.")

        if alert is not None and alert["phase"] != "IDLE":
            if alert["phase"] == "WAITING":
                lines.append(
                    f"First alert in {alert['next_alert_in']:.1f}s."
                )
            else:
                lines.append(
                    f"Bad posture {alert['bad_elapsed']:.1f}s | "
                    f"next alert in {alert['next_alert_in']:.1f}s | "
                    f"alerts: {alert['alert_count']}"
                )

        if issues:
            lines.append("Issues:")
            lines.extend(f"• {issue}" for issue in issues)

        if angles:
            lines.append("Metrics:")
            for key, value in angles.items():
                lines.append(f"• {key}: {value:.2f}")

        self.details_label.setText("\n".join(lines))

    def _show_message(self, message):
        self.window.statusBar().showMessage(message, 5000)

    def cleanup(self):
        self.session_tracker = finish_session(self.session_tracker)
        self.stop_camera(close_detector=True)

    def show(self):
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()


def check_detector():
    """Load the pose model and native libraries, then exit (used by CI)."""
    try:
        PoseDetector().close()
    except Exception as exc:
        print(f"Pose detector failed: {type(exc).__name__}: {exc}")
        return 1

    print("Pose detector loaded successfully.")
    return 0


def main():
    if "--check-detector" in sys.argv:
        return check_detector()

    app = QApplication(sys.argv)
    check_only = "--check" in sys.argv
    controller = MainWindowController(start_camera=not check_only)
    app.aboutToQuit.connect(controller.cleanup)

    if check_only:
        print("GUI loaded successfully.")
        return 0

    controller.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
