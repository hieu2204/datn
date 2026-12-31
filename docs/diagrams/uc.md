# Biểu đồ use case (mục 3.1)

Đặc tả 81 use case (mục 3.2) nằm trong `usecases.json`. UC-01 đến UC-52 giữ mã cũ, UC-53 đến UC-81 là mã mới (`is_new: true`).
Sinh lại: `python docs/diagrams/draw_usecases.py` rồi `python scripts/heavy.py -- node docs/diagrams/render.mjs uc-`.

Quy ước: đường liền nối tác nhân với use case; «include» đi từ use case gốc tới use case luôn được gọi; «extend» đi từ use case tùy chọn về use case gốc; mũi tên tam giác rỗng là kế thừa tác nhân.

| Thứ tự | Tệp (png/) | Chú thích hình | Use case |
|---|---|---|---|
| 1 | uc-01-tong-quat.png | Use case tổng quan | Gộp nhóm, không ghi mã |
| 2 | uc-02-tai-khoan.png | Use case tài khoản và đăng nhập | 07–11, 22–25, 48, 58 |
| 3 | uc-03-tra-cuu.png | Use case tra cứu công khai | 01–06 |
| 4 | uc-04-dat-lich.png | Use case đặt lịch và quản lý lịch hẹn | 14, 16–19, 21, 55–57, 79–81 |
| 5 | uc-05-sau-kham.png | Use case sau khám: kết quả, phí, đánh giá | 20, 40, 53, 54, 76 |
| 6 | uc-06-le-tan-tiep-nhan.png | Use case lễ tân: tiếp nhận và điều phối | 26–31, 49, 66–68, 80 |
| 7 | uc-07-le-tan-quay.png | Use case lễ tân: thu phí, hồ sơ, vắng mặt | 26, 30, 59–65, 72, 76 |
| 8 | uc-08-bac-si.png | Use case của bác sĩ | 32–34, 69–71 |
| 9 | uc-09-quan-tri-lich.png | Use case quản trị bác sĩ và lịch làm việc | 36–39, 74, 75, 78, 80 |
| 10 | uc-10-quan-tri-he-thong.png | Use case quản trị nội dung, tài khoản, hệ thống | 35, 40–43, 50–52, 72, 73 |
| 11 | uc-11-tro-ly-ai.png | Use case trợ lý AI | 12, 13, 15, 79, 81 |
| 12 | uc-12-tien-trinh-nen.png | Use case tiến trình nền | 44–47, 76–78 |
