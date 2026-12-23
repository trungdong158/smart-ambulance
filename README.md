# SMART AMBULANCE – Bản bàn giao thử nghiệm 2.1.0

Ứng dụng web mẫu hỗ trợ tiếp nhận yêu cầu, theo dõi trạng thái và trình diễn quy trình điều phối. Đây là sản phẩm thử nghiệm học thuật, **không phải hệ thống cấp cứu đang vận hành**.

## 1. Chạy trên Windows

Cài Python 3.10 trở lên, mở PowerShell tại thư mục dự án và chạy:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Mở trình duyệt tại `http://127.0.0.1:8000`. Cách dễ nhất là chạy `run_windows.bat`: tập lệnh tự tạo môi trường ảo, cài thư viện cần thiết và khởi động máy chủ.

## 2. Tài khoản trình diễn

- Điều phối: `demo-admin-123`
- Tài xế: `demo-driver-123`

Đây là mật khẩu mặc định để chạy thử trên máy cá nhân. Có thể đặt mật khẩu riêng trước khi khởi động bằng PowerShell:

```powershell
$env:SMART_AMBULANCE_ADMIN_PASSWORD = 'mat-khau-dieu-phoi-cua-ban'
$env:SMART_AMBULANCE_DRIVER_PASSWORD = 'mat-khau-tai-xe-cua-ban'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Không đưa mật khẩu mặc định lên máy chủ công khai. Cơ chế mật khẩu này chỉ là lớp bảo vệ trình diễn cơ bản, chưa thay thế hệ thống xác thực và quản lý nhân sự đạt chuẩn triển khai thực tế.

## 3. Luồng kiểm thử

1. Mở trang người cần hỗ trợ, cho phép GPS hoặc chọn điểm trên bản đồ.
2. Nhập mô tả và nhấn SOS. Yêu cầu được lưu vào SQLite với trạng thái `pending`.
3. Chọn “Điều phối demo”, nhập mật khẩu điều phối, chọn xe và cơ sở mẫu rồi phân công.
4. Chọn “Tài xế demo”, nhập mật khẩu tài xế và cập nhật tuần tự: đã nhận → đang đến vị trí → đã đến nơi → đang vận chuyển → hoàn tất.
5. Mở lại trang hoặc khởi động lại máy chủ để kiểm tra dữ liệu yêu cầu còn được lưu.

## 4. API chính

- `GET /api/health`: trạng thái máy chủ, cơ sở dữ liệu và nguồn đồ thị đường.
- `GET /api/state`: dữ liệu trình diễn hiện tại.
- `POST /api/staff/login`: kiểm tra mật khẩu khu vực nhân viên.
- `POST /api/cases`: tạo yêu cầu hỗ trợ công khai.
- `GET /api/cases/{id}`: xem yêu cầu và lịch sử.
- `POST /api/cases/{id}/dispatch`: phân công, yêu cầu vai trò điều phối.
- `POST /api/cases/{id}/status`: cập nhật trạng thái, yêu cầu vai trò tài xế.
- `WS /ws`: cập nhật trạng thái cho giao diện đang mở.

## 5. Bản đồ và thuật toán

Leaflet và lớp nền OpenStreetMap được tải từ Internet. Nếu thư viện bản đồ không tải được, phần tiếp nhận vẫn hoạt động nhưng bản đồ không hiển thị. GPS trên trình duyệt thường cần HTTPS hoặc `localhost`.

Mặc định ứng dụng thử tải mạng đường OpenStreetMap quanh khu vực trung tâm TP.HCM. Để cài phần hỗ trợ này, chạy `pip install -r requirements-osm.txt`. Nếu không có OSMnx hoặc không tải được dữ liệu, ứng dụng tự chuyển sang đồ thị tổng hợp để thử nghiệm thuật toán; API `/api/health` sẽ báo `road_source: synthetic_demo`. Đồ thị tổng hợp **không phải dữ liệu đường giao thông thực**.

## 6. Giới hạn phải công khai khi trình diễn

- Xe cứu thương và bệnh viện trong `app/world.py` là dữ liệu mẫu, không đại diện cho đơn vị/cơ sở có thật. Số giường là số liệu minh họa, không phải số giường trống thực tế.
- Chưa kết nối tổng đài 115, bệnh viện, trạm y tế, xe cứu thương thật, GPS phương tiện, dữ liệu giao thông trực tiếp, SMS hoặc thông báo đẩy.
- ETA chỉ là ước lượng trên đồ thị hiện có; không phải thời gian giao thông trực tiếp và không dùng để điều phối cấp cứu thật.
- Khu vực nhân viên có mật khẩu demo cơ bản; chưa có quản lý tài khoản cá nhân, phân quyền theo tổ chức, nhật ký bảo mật đầy đủ hoặc cơ chế triển khai an toàn công khai.
- Không chẩn đoán, phân loại mức độ cấp cứu hoặc thay thế nhân viên y tế. Khi có tình huống khẩn cấp thực tế tại Việt Nam, người dùng cần gọi 115.

## 7. Cấu trúc mã nguồn

- `app/main.py`: API, lưu trữ SQLite, xác thực demo và quy trình điều phối.
- `app/graph.py`: đồ thị đường, Dijkstra và ước lượng thời gian.
- `app/world.py`: dữ liệu xe và cơ sở y tế mẫu.
- `static/index.html`: giao diện web.
- `data/`: cơ sở dữ liệu và bộ nhớ đệm đồ thị được tạo khi chạy.
