import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
import urllib.request
import os
import time
from config import VISIBILITY_THRESHOLD

MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pose_landmarker.task")
# mediapipe 
def download_model():
    if not os.path.exists(MODEL_PATH):
        print("[INFO] Downloading pose model...")
        url = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task"
        with urllib.request.urlopen(url, timeout=30) as r, open(MODEL_PATH, "wb") as f:
            f.write(r.read())
        print("[INFO] Model downloaded.")

TRACKED_LANDMARKS = [
    0, 2, 5, 7, 8,
    11, 12, 13, 14, 15, 16,
]
NAMES = {
    0:  "NOSE",
    2:  "LEFT_EYE",
    5:  "RIGHT_EYE",
    7:  "LEFT_EAR",
    8:  "RIGHT_EAR",
    11: "LEFT_SHOULDER",
    12: "RIGHT_SHOULDER",
    13: "LEFT_ELBOW",
    14: "RIGHT_ELBOW",
    15: "LEFT_WRIST",
    16: "RIGHT_WRIST",
}
CONNECTIONS = [
    (0, 7), (0, 8), (7, 8),
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
]


def _visible(lms, index, threshold=VISIBILITY_THRESHOLD):
    return lms[index].visibility > threshold

class PoseDetector:
    def __init__(self): #cấu hình poselandmarrker, model, tạo detector,... (k))
        download_model()
        options = vision.PoseLandmarkerOptions(
            base_options=mp_python.BaseOptions(
                model_asset_path=MODEL_PATH,
                delegate=mp_python.BaseOptions.Delegate.CPU,
            ),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
        )
        self.detector = vision.PoseLandmarker.create_from_options(options)
        self.last_timestamp_ms = 0

    def detect(self, frame, draw_labels=True):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB) #màu
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb) #tạo ảnh 
        timestamp_ms = int(time.time() * 1000)
        if timestamp_ms <= self.last_timestamp_ms:
            timestamp_ms = self.last_timestamp_ms + 1
        self.last_timestamp_ms = timestamp_ms
        result = self.detector.detect_for_video(mp_image, timestamp_ms) # chạy model nhận diện pose (ngiowif)

        if not result.pose_landmarks:
            return frame, None

        annotated = frame.copy() # tạo bảnh copy của frame để vẽ 
        h, w = frame.shape[:2] 
        lms = result.pose_landmarks[0] #danh sách landmark

        for a, b in CONNECTIONS: #vẽ đường nối
            if not (_visible(lms, a) and _visible(lms, b)):
                continue
            ax, ay = int(lms[a].x * w), int(lms[a].y * h)
            bx, by = int(lms[b].x * w), int(lms[b].y * h)
            cv2.line(annotated, (ax, ay), (bx, by), (0, 200, 255), 2)

        for i in TRACKED_LANDMARKS: #điểm
            if not _visible(lms, i):
                continue
            cx, cy = int(lms[i].x * w), int(lms[i].y * h)
            cv2.circle(annotated, (cx, cy), 5, (0, 255, 0), -1)
            if draw_labels:
                cv2.putText(annotated, NAMES[i], (cx + 6, cy - 6),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 255, 0), 1)

        landmarks = {} #lưu landmark cho analayzer
        for i, name in NAMES.items(): 
            p = lms[i]
            landmarks[name] = {
                "x": p.x * w,
                "y": p.y * h,
                "z": p.z,
                "visibility": p.visibility,
            }

        return annotated, landmarks

    def close(self):
        self.detector.close()
