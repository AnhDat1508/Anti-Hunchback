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
COLOR_UNKNOWN = (120, 120, 120)
COLOR_WHITE   = (255, 255, 255)

STATUS_TEXT = {
    "GOOD":      "Good posture",
    "BAD_POSTURE": "Bad posture detected",
    "CALIBRATING": "Calibrating posture",
    "PARTIAL":   "Show your head and both shoulders",
    "NO_PERSON": "No person detected",
}


def draw_status(frame, status, issues, angles, alert, calibration):
    h, w = frame.shape[:2]
    color = {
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
    elif alert["phase"] != "IDLE":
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
    session_tracker = SessionTracker()

    try:
        detector = PoseDetector() #nhận diện cơ thể ở từng frame
        calibration.start()
        print("[INFO] Camera running. Press q to quit or r to recalibrate.")

        while True: #đọc từng frame 
            ret, frame = cap.read()
            if not ret:
                print("[WARNING] Cannot read frame.")
                break

            if MIRROR_CAMERA:
                frame = cv2.flip(frame, 1)

            frame, landmarks = detector.detect(frame) #trả về các điểm là detect được

            if landmarks is None:
                if calibration.is_calibrating():
                    calibration.update({}, is_complete_frame=False)
                    status, issues, angles = "CALIBRATING", [], {}
                else:
                    status, issues, angles = "NO_PERSON", [], {}
            else: #đưa ra các chỉ số, trạng thái,...
                if calibration.is_calibrating():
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
                        status, issues, angles = analyze_posture(
                            landmarks,
                            baseline=baseline,
                        )
                else:
                    status, issues, angles = analyze_posture(
                        landmarks,
                        baseline=calibration.baseline,
                    )
            raw_status = status
            status = posture_stabilizer.update(raw_status)
            if status != raw_status:
                issues = []

            #alert
            alert = alert_manager.update(status)
            session_tracker.update(status, alert)
            draw_status(frame, status, issues, angles, alert, calibration)

            cv2.imshow("Anti-Hunchback", frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("r"):
                calibration.start()
                alert_manager.update("CALIBRATING")
            elif key == ord("q"):
                break
    finally:
        try:
            summary = session_tracker.finish()
            print(
                f"[INFO] Session saved: {summary['duration_seconds']:.1f}s | "
                f"bad posture: {summary['bad_posture_seconds']:.1f}s | "
                f"alerts: {summary['alert_count']}"
            )
        except Exception as exc:
            print(f"[WARNING] Could not save session: {exc}")
        cap.release()
        if detector is not None:
            detector.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run()
