# CLAUDE.md

Ứng dụng Windows offline: lấy ý kiến chiến sĩ về chế độ, quyền lợi ở cấp đại đội. Luồng chính: biểu mẫu → đợt lấy ý kiến → in phiếu có tên → chụp ảnh → đọc ô đánh dấu → duyệt → thống kê → báo cáo. Phạm vi chức năng xem `README.md`.

Trả lời người dùng và viết chữ trên giao diện bằng tiếng Việt. Tên biến, hàm, bảng dữ liệu dùng tiếng Anh.

## Quy tắc bắt buộc

- **Offline:** không gọi mạng khi chạy. Phông chữ, icon, hình minh họa đều đóng kèm.
- **Dữ liệu thật không vào Git:** không commit danh sách quân nhân, tên đơn vị thật, ảnh phiếu, tệp `.db`. Test và dữ liệu mẫu chỉ dùng tên giả.
- **Không đoán im lặng:** chỗ đọc không chắc luôn đưa vào danh sách cần xem lại; phiếu chỉ tính vào thống kê khi cán bộ duyệt (`confirmed = 1`).
- **Không mất phiếu:** ghi dữ liệu trong transaction; sao lưu trước khi đổi cấu trúc bảng.
- **Câu hỏi mẫu không nêu mức tiền, định lượng, số ngày phép** hay quy định cụ thể, vì các mức này thay đổi.
- **Giấy phép:** không thêm PyMuPDF (AGPL), Qt Charts hay gói `PySide6` đầy đủ (chỉ dùng `PySide6-Essentials`). Biểu đồ tự vẽ bằng `QPainter`.

## Công nghệ

Python 3.12–3.13 64-bit, PySide6 Widgets, `sqlite3`, OpenCV. Phiên bản khóa trong `requirements.txt`; chỉ thêm thư viện khi thật cần.

## Cấu trúc

```
main.py          điểm khởi chạy
app/core/        nghiệp vụ thuần Python: câu hỏi, đợt, câu trả lời, thống kê (không import Qt)
app/data/        SQLite: schema, migration, truy vấn, sao lưu
app/sheet/       bố cục phiếu, in phiếu, đọc phiếu từ ảnh
app/importers/   nhập danh sách từ Excel
app/reports/     nội dung báo cáo (model) và cách xuất: HTML/PDF, Word, Excel
app/demo/        dữ liệu mẫu và ảnh phiếu giả
app/ui/          cửa sổ, trang, thành phần dùng chung, theme.py
assets/          phông chữ, icon SVG, hình minh họa, âm thanh, câu hỏi mẫu
tools/           chạy từ mã nguồn, đóng gói, cấp license, tạo icon, chụp màn hình
tests/
```

`app/ui` gọi `app/core` và `app/data`, không có chiều ngược lại. Câu SQL chỉ nằm trong `app/data`.

## Quy tắc nghiệp vụ

- Sáu loại câu (`core/questions.py`): `single`, `multi`, `yesno`, `rating`, `grid`, `text`. `rating` và `grid` dùng chung thang hài lòng 5 bậc, từ 1 (rất không hài lòng) đến 5 (rất hài lòng).
- Câu trả lời một câu là `Answer(marks, text)`: `marks` có một phần tử cho mỗi dòng ô (câu `grid` có nhiều dòng), mỗi phần tử là bộ chỉ số ô đã chọn, tính từ 0.
- Tỷ lệ hài lòng = số lượt chọn bậc 4 và 5 ÷ số lượt có trả lời. Bỏ trống không tính vào mẫu số.
- Khi tạo đợt, chép nguyên văn câu hỏi, tên, đơn vị và **bố cục phiếu** vào đợt. Sửa biểu mẫu hay danh sách không ảnh hưởng đợt đã tạo.
- Tỷ lệ thu phiếu = số phiếu đã duyệt ÷ số người trong đợt.
- Chiến sĩ đã có phiếu thì không xóa hẳn, chỉ ẩn khỏi danh sách.
- Phục hồi: kiểm tra bản sao ở thư mục tạm, lưu dữ liệu hiện tại vào `backups`, rồi mới thay.

## License key

- Chỉ bản đóng gói hỏi key (`app/activation.py`). Key là chữ ký Ed25519 trên UUID của máy, mở đầu bằng `YK-`; phần mềm chỉ chứa khóa công khai (`app/license_public.py`, tự sinh khi đóng gói, không commit).
- Khóa bí mật và sổ cấp key nằm ngoài mã nguồn, trên máy người cấp. Không bao giờ đưa vào Git, bộ cài hay nhật ký.
- Không đổi `_MESSAGE`, `PREFIX` trong `core/license.py` và `AppId` trong `installer.iss`: đổi thì key đã cấp hoặc việc cài đè bản cũ bị hỏng.

## Phiếu và đọc ảnh

- Câu hỏi dài ngắn khác nhau nên bố cục tính lúc tạo đợt (`sheet/compose.py`), lưu dạng JSON tính bằng mm. In và đọc cùng dùng bố cục đã lưu, **không tính lại**.
- Mỗi trang có 4 mã góc ArUco `DICT_4X4_50`; trang p dùng id 4p đến 4p+3, tối đa 12 trang. Mã QR chứa mã đợt, số phiếu, số trang, không chứa họ tên.
- Trong ô đánh dấu không in gì. Dòng kẻ của phần ghi chép phải nhạt hơn ngưỡng đen.
- Các bước đọc: tìm 4 mã góc → nắn phẳng → khử bóng → dò lại vị trí từng ô (giấy cong) → đo độ đen → đọc QR.
- Dấu X khoảng 10–60% diện tích ô; ô tô kín là ô đã hủy khi có ô khác được chọn. Mọi trường hợp như vậy đều ghi vào cần xem lại. Ngưỡng nằm trong `core/marks.py`, mới thử bằng ảnh giả, cần chỉnh theo ảnh thật.
- Đọc ảnh bằng `np.fromfile` + `cv2.imdecode`, vì `cv2.imread` lỗi với đường dẫn tiếng Việt trên Windows.
- Đọc ảnh ở luồng nền (`ScanJob`); ghi dữ liệu ở luồng chính.

## Giao diện

Nền trắng xám, nhấn vàng nhạt, bo góc lớn, có hình minh họa và chuyển động nhẹ.

- Thanh bên trái chứa các trang, mục đang mở có nền vàng nhạt. Nút chính màu vàng, chữ đậm màu tối.
- Màu khai báo trong `app/ui/theme.py`, không viết mã màu ở nơi khác. Chữ trên nền vàng dùng màu tối, không dùng trắng.
- Phông Be Vietnam Pro; báo cáo dùng Tinos (cùng số đo với Times New Roman).
- Icon Lucide, không dùng emoji. Không chỉ dùng màu để phân biệt trạng thái.
- Dùng được ở 1366×768 và tỷ lệ hiển thị Windows 125%, 150%.
- Dùng lại thành phần có sẵn: `widgets.button`, `Panel`, `PageHeader`; `dialogs.inform`, `confirm`, `toast`, `OverlayDialog`; `table.RowTable`. Không dùng `QMessageBox` khi cửa sổ chính đã mở.
- Trang mở ra gọi `on_show()`; trang có việc dở khai báo `may_leave()`.

## Lệnh

```bash
python -m pip install -r requirements.txt
python main.py                        # người dùng chạy bằng chay.bat hoặc F5 trong VS Code
python -m pytest -q tests/test_x.py   # chạy test liên quan trước, cả bộ khi xong việc
ruff check . && ruff format .
python tools/screenshots.py /tmp/anh             # chụp mọi màn hình ở 1366×728
python tools/screenshots.py /tmp/anh 1093 583 1.25   # màn hình nhỏ, tỷ lệ 125%
```

Trên Linux không có màn hình: đặt `QT_QPA_PLATFORM=offscreen` và cài `libegl1 libgl1 libxkbcommon0 libdbus-1-3 libfontconfig1`.

## Cách làm việc

- Bắt buộc có test cho: đọc phiếu, quy tắc hiểu dấu, thống kê, sao lưu và phục hồi.
- Sửa giao diện xong phải chụp màn hình và xem lại trước khi báo hoàn thành.
- Giữ tệp này ngắn; cập nhật khi quyết định thay đổi.
