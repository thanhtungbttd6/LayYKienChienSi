# Lấy ý kiến chiến sĩ

Phần mềm Windows chạy offline, giúp cán bộ đại đội lấy ý kiến chiến sĩ về chế độ, quyền lợi: soạn biểu mẫu, in phiếu có tên từng người, chụp ảnh phiếu để máy đọc, rồi thống kê và in báo cáo.

## Quy trình

1. **Chiến sĩ**: nhập danh sách từ Excel hoặc thêm từng người.
2. **Biểu mẫu**: dùng biểu mẫu có sẵn, thêm câu từ ngân hàng câu hỏi mẫu hoặc tự đặt câu mới. Xem trước tờ phiếu ngay khi soạn.
3. **Đợt lấy ý kiến**: đặt tên đợt, chọn biểu mẫu, chọn người tham gia. Phần mềm tạo cho mỗi người một phiếu có tên và mã riêng, in ngay hoặc lưu PDF.
4. **Nhập phiếu**: chụp từng trang phiếu bằng điện thoại, chép ảnh vào máy, kéo thả vào phần mềm. Máy tự nhận người và đọc các ô đã đánh dấu.
5. **Duyệt**: xem lại từng phiếu cạnh ảnh chụp, sửa chỗ máy chưa chắc, gõ lại phần chiến sĩ viết tay.
6. **Thống kê, Báo cáo**: xem biểu đồ, so sánh đơn vị, in báo cáo hoặc xuất Word, PDF, Excel.

## Chức năng

| Trang | Nội dung |
| --- | --- |
| Tổng quan | Số liệu chung, đợt đang làm, mức hài lòng qua các đợt, việc cần làm tiếp |
| Chiến sĩ | Tìm, lọc, sắp xếp, thêm, sửa, xóa; nhập Excel có kiểm tra lỗi; quản lý trung đội |
| Biểu mẫu | Biểu mẫu có sẵn và tự tạo; 6 loại câu hỏi; ngân hàng câu hỏi mẫu theo 10 nhóm chế độ |
| Đợt lấy ý kiến | Tạo đợt, theo dõi số phiếu đã thu, in phiếu cho cả đợt hoặc vài người |
| Nhập phiếu | Đọc ảnh JPG, PNG, PDF; nhận người qua mã QR; duyệt từng phiếu; nhập tay khi thiếu ảnh |
| Thống kê | Kết quả từng câu, mức hài lòng theo nhóm chế độ và theo trung đội, ý kiến viết tay |
| Báo cáo | Báo cáo theo thể thức văn bản hành chính, xem trước, in, xuất Word, PDF, Excel |
| Cài đặt | Tên đơn vị, người ký, lời dặn trên phiếu, âm thanh, sao lưu, phục hồi, dữ liệu mẫu |

**Loại câu hỏi:** chọn một, chọn nhiều, có hoặc không, mức hài lòng 5 bậc, bảng đánh giá nhiều nội dung, ghi chép tự do. Câu chọn một và chọn nhiều có thể thêm ô "Ý kiến khác".

## Chạy trên máy Windows

Cần cài sẵn [Git](https://git-scm.com/download/win) và [Python 3.13 bản 64-bit](https://www.python.org/downloads/windows/) (khi cài, đánh dấu **Add python.exe to PATH**).

```powershell
git clone https://github.com/thanhtungbttd6/LayYKienChienSi.git
cd LayYKienChienSi
.\chay.bat
```

Lần đầu `chay.bat` tự tạo `.venv` và tải thư viện, cần có mạng. Các lần sau mở ngay, không cần mạng. Trong VS Code, mở thư mục này rồi bấm **F5** cũng chạy như vậy.

Lấy bản mới: `git pull`, rồi chạy lại `.\chay.bat`.

### Xem thử bằng dữ liệu mẫu

Bấm **Dữ liệu mẫu** ở cuối thanh bên trái. Phần mềm tạo 45 chiến sĩ giả, vài đợt đã có kết quả và một đợt đang chờ nhập, kèm sẵn ảnh phiếu giả để thử đọc ảnh. Dữ liệu mẫu nằm ở thư mục riêng, không lẫn vào dữ liệu của đơn vị. Bấm lần nữa để quay về.

## Chụp phiếu thế nào cho máy đọc tốt

- Chụp từng trang, thấy đủ **bốn ô vuông đen ở bốn góc**.
- Để phiếu phẳng, đủ sáng. Nghiêng, xoay ngang hoặc có bóng nhẹ vẫn đọc được.
- Chiến sĩ đánh dấu **X** hoặc **✓** vào ô. Muốn đổi thì **tô kín ô cũ** rồi đánh dấu ô khác.
- iPhone: chọn Cài đặt > Camera > Định dạng > **Tương thích nhất** để ảnh lưu dạng JPG.

## Giới hạn cần biết

- Phần mềm đọc **ô đánh dấu**. **Chữ viết tay** không tự chuyển thành chữ: phần mềm cắt đúng ảnh chỗ viết, cán bộ nhìn ảnh và gõ lại.
- Phiếu đọc từ ảnh phải được cán bộ **duyệt** mới tính vào thống kê.
- Phiếu có ghi tên nên kết quả gắn với từng người. Cần giữ kín phiếu giấy và tệp dữ liệu.

## Tạo bộ cài gửi khách

Làm trên máy Windows đã chạy được `chay.bat`, cần có mạng.

1. `git pull`, rồi bấm đúp **`dong-goi.bat`** và đợi vài phút.
2. Máy chưa có [Inno Setup](https://jrsoftware.org/isdl.php) thì cửa sổ lệnh hỏi, gõ `C` rồi Enter để tự cài. Chỉ cần làm một lần.
3. Gửi khách tệp `dist\CaiDat-LayYKienChienSi-1.0.0.exe`. Bộ cài có sẵn dữ liệu mẫu, không cần Python và không cần quyền quản trị.

Không cài Inno Setup thì kết quả là tệp `.zip`: khách giải nén rồi mở `LayYKienChienSi.exe`.

Ra bản mới: tăng `__version__` trong `app/__init__.py` rồi đóng gói lại. Khách cài đè, dữ liệu và license vẫn giữ nguyên.

### Cấp license key

Mỗi key chỉ dùng cho một máy, gắn với UUID của máy và kiểm tra không cần mạng. Key mở đầu bằng `YK-`, không dùng lẫn với NhanThucChinhTri.

1. Khách mở phần mềm lần đầu, bấm **Sao chép** rồi gửi UUID cho bạn.
2. Bạn bấm đúp **`cap-license.bat`**, dán UUID, bấm **Tạo key**.
3. Gửi khách key hoặc tệp `license.key`. Khách dán vào rồi bấm **Kích hoạt**.

Khóa bí mật tự sinh ở lần chạy đầu, nằm trong `%LOCALAPPDATA%\LayYKienChienSi-CapLicense`, cùng sổ các key đã cấp. **Hãy chép thư mục này ra USB cất riêng, không gửi cho ai và không đưa lên GitHub.** Mất khóa thì không cấp thêm được key cho các bản đã gửi. Đóng gói ở máy khác thì chép thư mục này sang trước, để key cũ vẫn dùng được.

Chạy từ mã nguồn thì không hỏi key, vì vậy **nên để kho mã ở chế độ riêng tư**.

## Dữ liệu

Phần mềm không kết nối mạng. Dữ liệu nằm trong `%LOCALAPPDATA%\LayYKienChienSi`; thư mục `backups` ở đó giữ bản sao của 10 ngày dùng gần nhất (không kèm ảnh). Bản sao lưu đầy đủ: **Cài đặt > Sao lưu ngay**.

## Công nghệ

Python, PySide6, SQLite, OpenCV. Phông Be Vietnam Pro và Tinos (OFL), icon Lucide (ISC). Một phần logic lấy từ hai phần mềm NhanThucChinhTri và CheDoNgayTuan. Quy ước viết mã nằm trong [CLAUDE.md](CLAUDE.md).
