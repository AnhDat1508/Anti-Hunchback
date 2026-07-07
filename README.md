# Anti-Hunchback

Anti-Hunchback là ứng dụng desktop viết bằng Python, dùng webcam để theo dõi tư thế ngồi. Ứng dụng nhận diện các điểm trên phần thân trên bằng MediaPipe Pose Landmarker, cho người dùng hiệu chỉnh tư thế ngồi thẳng, sau đó cảnh báo khi phát hiện tư thế xấu kéo dài.

## Tính Năng Chính

- Hiển thị camera theo thời gian thực.
- Nhận diện tư thế bằng MediaPipe.
- Hiệu chỉnh tư thế ngồi đúng cho từng người dùng.
- Phân tích độ nghiêng vai, độ lệch đầu, đầu cúi thấp và đầu đưa về phía trước.
- Ổn định trạng thái tư thế để tránh nhảy trạng thái liên tục.
- Cảnh báo bằng giao diện và âm thanh khi ngồi sai tư thế quá lâu.
- Lưu lịch sử phiên sử dụng vào file JSON.
- Mở cửa sổ riêng để xem lịch sử phiên sử dụng.
- Giao diện desktop bằng PySide6, có phần chỉnh thông số.

## Cách Chạy Trên Máy

Chạy giao diện chính:

```bash
.venv/bin/python app/gui_main.py
```

Chạy test:

```bash
.venv/bin/python -m unittest discover -s tests
```

Kiểm tra giao diện có load được hay không mà không mở camera:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python app/gui_main.py --check
```

## Cách Sử Dụng

1. Mở ứng dụng.
2. Ngồi thẳng trước camera.
3. Bấm `Start Calibration`.
4. Giữ tư thế ngồi thẳng và ổn định cho đến khi calibration hoàn tất.
5. Ứng dụng bắt đầu theo dõi tư thế.
6. Nếu tư thế xấu kéo dài quá ngưỡng cảnh báo, ứng dụng sẽ hiển thị cảnh báo và có thể phát âm thanh.
7. Bấm `Stop Tracking` để dừng camera và lưu phiên hiện tại.
8. Bấm `View Session History` để xem lịch sử phiên trong cửa sổ riêng.

## File Dữ Liệu

Dữ liệu người dùng được lưu trong:

```text
data/settings.json
data/session_history.json
```

Thư mục `data/` được bỏ qua bởi Git.

## Tài Liệu

- [Tài liệu tính năng](docs/features.md)
- [Mục lục tài liệu](docs/README.md)
