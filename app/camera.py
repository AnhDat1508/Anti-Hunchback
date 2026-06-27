import cv2
from alert import AlertManager
from calibration import CalibrationManager
from config import (
    CAMERA_HEIGHT,
    CAMERA_WIDTH,
    MIRROR_CAMERA,
    CAMERA_INDEX,
)
from pose_detector import PoseDetector
from posture_analyzer import analyze_posture
from posture_stabilizer import PostureStabilizer
from session_tracker import SessionTracker

COLOR_GOOD    = (0, 200, 0)
COLOR_BAD     = (0, 0, 220)
COLOR_ALERT   = (0, 140, 255)
COLOR_CALIBRATION = (220, 150, 0)
COLOR_READY = (90, 90, 90)
COLOR_UNKNOWN = (120, 120, 120)
COLOR_WHITE   = (255, 255, 255)

STATUS_TEXT = {
    "READY":     "Press c to calibrate",
    "GOOD":      "Good posture",
    "BAD_POSTURE": "Bad posture detected",
    "CALIBRATING": "Calibrating posture",
    "PARTIAL":   "Show your head and both shoulders",
    "NO_PERSON": "No person detected",
}


def draw_status(frame, status, issues, angles, alert, calibration):
    h, w = frame.shape[:2]
    color = {
        "READY": COLOR_READY,
        "GOOD": COLOR_GOOD,
        "BAD_POSTURE": COLOR_BAD,
        "CALIBRATING": COLOR_CALIBRATION,
    }.get(status, COLOR_UNKNOWN)

    cv2.rectangle(frame, (0, 0), (w, 50), color, -1)
    cv2.putText(frame, STATUS_TEXT.get(status, status), (10, 35),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, COLOR_WHITE, 2)

    second_bar_visible = False
    if calibration.is_calibrating():
        second_bar_visible = True
        cv2.rectangle(frame, (0, 50), (w, 95), COLOR_CALIBRATION, -1)
        if calibration.is_collecting():
            calibration_text = (
                f"Sit upright and still: {calibration.remaining():.1f}s | "
                f"samples: {calibration.sample_count()}"
            )
        else:
            calibration_text = (
                f"Show head and both shoulders | "
                f"samples: {calibration.sample_count()}/{calibration.min_samples}"
            )
        cv2.putText(frame, calibration_text, (10, 82),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, COLOR_WHITE, 2)
    elif status == "READY":
        second_bar_visible = True
        cv2.rectangle(frame, (0, 50), (w, 95), COLOR_READY, -1)
        cv2.putText(frame, "Sit upright, then press c to start calibration | q to quit",
                    (10, 82), cv2.FONT_HERSHEY_SIMPLEX, 0.65, COLOR_WHITE, 2)
    elif alert is not None and alert["phase"] != "IDLE":
        second_bar_visible = True
        cv2.rectangle(frame, (0, 50), (w, 95), COLOR_ALERT, -1)
        if alert["phase"] == "WAITING":
            alert_text = (
                f"Bad posture: first alert in {alert['next_alert_in']:.1f}s"
            )
        else:
            alert_text = (
                f"Bad posture {alert['bad_elapsed']:.1f}s | "
                f"next alert in {alert['next_alert_in']:.1f}s | "
                f"alerts: {alert['alert_count']}"
            )
        cv2.putText(frame, alert_text, (10, 82),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, COLOR_WHITE, 2)

    y = h - 10
    for key, val in angles.items():
        cv2.putText(frame, f"{key}: {val:.2f}", (10, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        y -= 22

    for i, issue in enumerate(issues):
        issue_y = 120 + i * 25 if second_bar_visible else 70 + i * 25
        cv2.putText(frame, issue, (10, issue_y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_BAD, 2)


def finish_session(session_tracker):
    if session_tracker is None:
        return None

    try:
        summary = session_tracker.finish()
        print(
            f"[INFO] Session saved: {summary['duration_seconds']:.1f}s | "
            f"bad posture: {summary['bad_posture_seconds']:.1f}s | "
            f"alerts: {summary['alert_count']}"
        )
    except Exception as exc:
        print(f"[WARNING] Could not save session: {exc}")

    return None


def run():
    # open camera
    cap = cv2.VideoCapture(CAMERA_INDEX) 
    if not cap.isOpened():
        print("[ERROR] Cannot open camera!")
        return
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

    detector = None
    alert_manager = AlertManager()
    calibration = CalibrationManager()
    posture_stabilizer = PostureStabilizer()
    session_tracker = None

    try:
        detector = PoseDetector() #nhận diện cơ thể ở từng frame
        print("[INFO] Camera running. Press c to calibrate, r to recalibrate, or q to quit.")

        while True: #đọc từng frame 
            ret, frame = cap.read()
            if not ret:
                print("[WARNING] Cannot read frame.")
                break

            if MIRROR_CAMERA:
                frame = cv2.flip(frame, 1)

            frame, landmarks = detector.detect(frame) #trả về các điểm là detect được

            status, issues, angles = "READY", [], {}

            if calibration.is_calibrating():
                if landmarks is None:
                    calibration.update({}, is_complete_frame=False)
                    status, issues, angles = "CALIBRATING", [], {}
                else:
                    raw_status, _, angles = analyze_posture(landmarks)
                    is_complete_frame = raw_status != "PARTIAL"
                    baseline = calibration.update(
                        angles,
                        is_complete_frame=is_complete_frame,
                    )
                    if baseline is None:
                        status, issues = "CALIBRATING", []
                    else:
                        print(f"[INFO] Calibration complete: {baseline}")
                        alert_manager = AlertManager()
                        posture_stabilizer = PostureStabilizer()
                        session_tracker = SessionTracker()
                        status, issues, angles = analyze_posture(
                            landmarks,
                            baseline=baseline,
                        )
            elif calibration.baseline is not None:
                if landmarks is None:
                    status, issues, angles = "NO_PERSON", [], {}
                else:
                    status, issues, angles = analyze_posture(
                        landmarks,
                        baseline=calibration.baseline,
                    )

            tracking_ready = (
                calibration.baseline is not None
                and not calibration.is_calibrating()
            )

            if tracking_ready:
                raw_status = status
                status = posture_stabilizer.update(raw_status)
                if status != raw_status:
                    issues = []

                #alert
                alert = alert_manager.update(status)
                if session_tracker is not None:
                    session_tracker.update(status, alert)
            else:
                alert = None

            draw_status(frame, status, issues, angles, alert, calibration)

            cv2.imshow("Anti-Hunchback", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("c"), ord("r")):
                session_tracker = finish_session(session_tracker)
                calibration.start()
                alert_manager = AlertManager()
                posture_stabilizer = PostureStabilizer()
                print("[INFO] Calibration started. Sit upright and still.")
            elif key == ord("q"):
                break
    finally:
        session_tracker = finish_session(session_tracker)
        cap.release()
        if detector is not None:
            detector.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run()
