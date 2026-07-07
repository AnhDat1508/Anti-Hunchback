# Anti-Hunchback - Tài Liệu Tính Năng

Anti-Hunchback là ứng dụng desktop dùng webcam để theo dõi tư thế ngồi. Ứng dụng nhận diện các điểm trên phần thân trên bằng MediaPipe Pose Landmarker, cho người dùng calibration tư thế ngồi đúng, sau đó cảnh báo khi phát hiện tư thế xấu trong một khoảng thời gian.

## 1. Theo Dõi Camera Theo Thời Gian Thực

- Mở camera bằng OpenCV.
- Hiển thị khung hình camera trong giao diện PySide6.
- Hỗ trợ lật gương camera bằng tùy chọn `MIRROR_CAMERA`.
- Có thể chỉnh `CAMERA_INDEX`, `CAMERA_WIDTH`, `CAMERA_HEIGHT` trong giao diện settings.

## 2. Nhận Diện Pose

- Dùng MediaPipe Pose Landmarker để nhận diện cơ thể.
- File model được đặt trong project tại `app/pose_landmarker.task`.
- Theo dõi các điểm quan trọng như mũi, tai trái/phải, vai trái/phải, khuỷu tay và cổ tay.
- Các landmark được dùng để tính toán các chỉ số tư thế ở từng frame.

## 3. Calibration Tư Thế Đúng

Ứng dụng cần người dùng calibration trước khi bắt đầu theo dõi tư thế. Người dùng ngồi thẳng, giữ ổn định, sau đó bấm `Start Calibration`.

Trong lúc calibration:

- Ứng dụng yêu cầu thấy rõ đầu và hai vai.
- Chỉ thu mẫu khi frame có đủ landmark cần thiết.
- Nếu thiếu landmark, timer và sample calibration sẽ reset.
- Khi đủ thời gian và đủ số mẫu, ứng dụng tạo baseline bằng median của các metric.

Các thông số liên quan:

- `CALIBRATION_DURATION_SECONDS`
- `MIN_CALIBRATION_SAMPLES`

## 4. Phân Tích Tư Thế

Sau khi có baseline, ứng dụng phân tích các metric:

- Độ nghiêng vai: `shoulder_tilt_deg`.
- Độ lệch đầu so với tâm vai: `head_center_offset`.
- Đầu cúi xuống thấp: `head_height_ratio`.
- Đầu đưa về phía trước theo trục sâu: `head_depth_offset`.

Các trạng thái của ứng dụng:

- `READY`: chưa calibration.
- `CALIBRATING`: đang calibration.
- `GOOD`: tư thế tốt.
- `BAD_POSTURE`: tư thế xấu.
- `PARTIAL`: thấy người nhưng thiếu landmark cần thiết.
- `NO_PERSON`: không phát hiện người.

## 5. Ổn Định Trạng Thái

Ứng dụng dùng `PostureStabilizer` để tránh việc trạng thái nhảy liên tục giữa `GOOD` và `BAD_POSTURE`.

Cơ chế ổn định:

- Dùng cửa sổ thời gian ngắn để tính tỷ lệ trạng thái.
- Chỉ đổi trạng thái khi một trạng thái chiếm đủ tỷ lệ dominance.
- Cho phép mất landmark trong một khoảng grace ngắn trước khi chuyển sang `PARTIAL` hoặc `NO_PERSON`.

Các thông số liên quan:

- `STATUS_STABILIZATION_WINDOW_SECONDS`
- `STATUS_DOMINANCE_RATIO`
- `MISSING_STATUS_GRACE_SECONDS`

## 6. Cảnh Báo Tư Thế Xấu

Khi trạng thái ổn định là `BAD_POSTURE` liên tục quá ngưỡng, ứng dụng sẽ cảnh báo.

Cảnh báo hiện có:

- Hiển thị thông tin cảnh báo trên giao diện.
- In thông báo cảnh báo ra console.
- Phát âm thanh bằng `sounddevice` nếu `SOUND_ALERT_ENABLED = True`.
- Lặp lại cảnh báo sau thời gian cooldown.

Các thông số liên quan:

- `ALERT_AFTER_SECONDS`
- `ALERT_REPEAT_SECONDS`
- `SOUND_ALERT_ENABLED`
- `SOUND_ALERT_DURATION_SECONDS`

## 7. Lưu Lịch Sử Phiên Sử Dụng

Sau khi calibration xong, ứng dụng bắt đầu tính session. Khi recalibrate, restart camera, quit app hoặc cleanup, session hiện tại sẽ được lưu.

File lịch sử mặc định:

```text
data/session_history.json
```

Mỗi session có các thông tin:

- Thời gian bắt đầu.
- Thời gian kết thúc.
- Tổng thời gian sử dụng.
- Tổng thời gian tư thế tốt.
- Tổng thời gian tư thế xấu.
- Tổng thời gian đã phân loại.
- Tỷ lệ tư thế tốt/xấu.
- Số lần cảnh báo.
- Thời lượng theo từng trạng thái.

Người dùng có thể bấm `View Session History` để mở cửa sổ riêng xem:

- Tổng số phiên đã lưu.
- Tổng thời gian sử dụng.
- Tổng thời gian tư thế xấu.
- Tổng số lần cảnh báo.
- Danh sách các phiên gần nhất.

## 8. Giao Diện Desktop

File giao diện:

```text
app/ui/main_window.ui
```

Giao diện có:

- Camera preview.
- Trạng thái hiện tại.
- Live details: calibration, issues, metrics, alert countdown.
- Nút `Start Calibration`.
- Nút `Recalibrate`.
- Nút `Stop Tracking`.
- Nút `View Session History`.
- Các nhóm setting có thể mở/đóng:
  - Calibration
  - Alert
  - Camera
  - Stabilizer
  - Posture Analysis
- Nút `Save Settings`.
- Nút `Quit`.

## 9. Settings

File settings mặc định:

```text
data/settings.json
```

Nếu file settings chưa tồn tại, ứng dụng sẽ tạo từ giá trị mặc định trong `app/config.py`.

Các settings có thể chỉnh trong GUI:

- Thời gian calibration.
- Thời gian bắt đầu cảnh báo.
- Thời gian lặp lại cảnh báo.
- Thời gian phát âm thanh.
- Bật/tắt âm thanh.
- Camera index.
- Độ rộng/cao camera.
- Bật/tắt mirror camera.
- Window ổn định trạng thái.
- Dominance ratio.
- Missing grace.
- Các ngưỡng phân tích tư thế.

## 10. Chạy Và Kiểm Tra

Chạy GUI:

```bash
.venv/bin/python app/gui_main.py
```

Kiểm tra GUI load không mở camera:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python app/gui_main.py --check
```

Chạy test:

```bash
.venv/bin/python -m unittest discover -s tests
```
