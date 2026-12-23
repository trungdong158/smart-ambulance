# Bien ban ban giao - SMART AMBULANCE 3.0.0

## Thành phần đã kiểm tra
- Trang web công khai và API hoạt động trên máy phát triển.
- Tạo yêu cầu và lưu trữ bằng SQLite.
- Khu vực điều phối có kiểm tra mật khẩu; thao tác phân công yêu cầu vai trò điều phối.
- Khu vực tài xế có kiểm tra mật khẩu; thao tác cập nhật trạng thái yêu cầu vai trò tài xế.
- Luồng trạng thái có kiểm tra chuyển bước.
- Xe và sức chứa mẫu được giải phóng khi nhiệm vụ hoàn tất/hủy; trạng thái nhiệm vụ đang chạy được khôi phục từ SQLite khi khởi động lại.
- Giao diện vẫn tiếp nhận yêu cầu nếu thư viện bản đồ không tải được; tuy nhiên cần Internet để có bản đồ nền và Leaflet.
- Yêu cầu mới được phân loại sơ bộ từ mô tả bằng bộ từ khóa; kết quả chỉ hỗ trợ điều phối demo và không thay thế đánh giá y tế.
- Điều phối có thể chọn xe/cơ sở thủ công hoặc dùng đề xuất tự động theo xe rảnh và chuyên khoa/cơ sở có giường mẫu.
- Cập nhật trạng thái tài xế xác thực xe được gán và chỉ cho phép chuỗi chuyển trạng thái hợp lệ.

## Kết quả kiểm thử tự động trong môi trường đóng gói
- Biên dịch cú pháp Python: đạt.
- `GET /api/health`, `GET /api/state`, tải trang `/`: đạt.
- Tạo yêu cầu: đạt.
- Từ chối phân công khi thiếu thông tin xác thực: đạt.
- Đăng nhập điều phối và phân công xe/cơ sở mẫu: đạt.
- Cập nhật đủ chuỗi trạng thái của tài xế đến hoàn tất: đạt.
- Giải phóng xe sau khi hoàn tất: đạt.
- Từ chối mật khẩu sai: đạt.

## Những gì chưa được xác nhận
Chưa kiểm thử trên nhiều máy Windows khác nhau, chưa thử tải cao, chưa kiểm thử xâm nhập, chưa tích hợp với tổng đài 115 hoặc bất kỳ cơ sở y tế/đơn vị xe cứu thương thực tế nào. Dữ liệu xe, bệnh viện và giường bệnh đều là dữ liệu mẫu. Nguồn mạng đường có thể rơi về đồ thị tổng hợp nếu không tải được OpenStreetMap.

## Cảnh báo sử dụng
Chỉ dùng trong môi trường trình diễn/học thuật. Không dùng để tiếp nhận hay điều phối ca cấp cứu thực tế. Gọi 115 trong trường hợp cấp cứu thật.

- Sau khi phân công, API lưu hai chuỗi tọa độ tuyến đường trên đồ thị: từ vị trí xe đến điểm yêu cầu và từ điểm yêu cầu đến cơ sở mẫu. Giao diện điều phối vẽ hai tuyến này nếu bản đồ đã tải được.
