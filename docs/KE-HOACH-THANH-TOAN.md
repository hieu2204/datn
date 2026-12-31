# Kế hoạch tích hợp thanh toán payOS

Cập nhật 31/12/2026. Trạng thái: **đã chốt trả sau khi khám, chưa sửa mã**.

## 1. Phạm vi

- Chỉ thu khi lịch đã `completed`. Đặt lịch online vẫn không mất tiền, **không có hoàn tiền**.
- **Bác sĩ ghi, lễ tân thu.** Bác sĩ chọn dịch vụ đã làm từ bảng giá trên `/bs`. Lễ tân nhận **phiếu thu** điền sẵn phí khám (`appointment.fee`) cộng các dịch vụ đó.
- Trả bằng **QR payOS** hoặc **tiền mặt**. Người bệnh cũng xem phiếu và quét QR được trong tài khoản.
- Không làm: hóa đơn điện tử, thẻ, ví, tính mức hưởng BHYT, thu tiền trước khi làm xét nghiệm.
- Lịch dùng BHYT: lễ tân nhập tay số tiền người bệnh tự trả, kèm ghi chú.
- Thiếu khóa payOS thì ẩn QR, vẫn thu tiền mặt được. AI không có tool thanh toán.
- Luồng đặt, đổi, hủy lịch và `slot_claims` giữ nguyên.

## 2. Ba điểm phải xử lý đúng

1. **Tiền thật.** payOS không có sandbox. Thêm `PAYOS_TEST_AMOUNT` (ví dụ 2000) ghi đè số tiền gửi payOS khi `APP_ENV` khác `production`; `production` mà còn đặt biến này thì từ chối khởi động.
2. **Không mở tunnel vào máy dev.** Ở `APP_ENV=dev`, `/dev/mailbox` công khai (đọc được OTP) và tài khoản mẫu dùng mật khẩu trong seed. Giai đoạn đầu không dùng webhook: server hỏi payOS trạng thái, chạy được trên `localhost`.
3. **`orderCode` không được lặp** kể cả sau `demo-reset`: sinh từ giờ thật cộng số ngẫu nhiên. Hạn của QR cũng tính từ `clock.real_now()` vì đồng hồ demo bị lệch.

## 3. Thiết kế

**Bảng `payments`** (migration `0006_payments`): `id`, `appointment_id`, `items` (jsonb, chụp tên và giá lúc lập), `amount`, `method` (`cash`/`qr`), `status`, `note`, `order_code` (bigint, unique), `payment_link_id`, `qr_code`, `bin`, `account_number`, `account_name`, `description`, `reference`, `expires_at`, `paid_at`, `created_by`, `created_at`. Unique `(appointment_id) WHERE status IN ('pending','paid')`.

**Bảng `appointment_services`** (cùng migration): `id`, `appointment_id`, `service_code`, `name`, `price`, `quantity`, `created_by`, `created_at`; unique `(appointment_id, service_code)`. Tên và giá chụp lúc bác sĩ ghi.

**`PaymentStatus`:** `pending`, `paid`, `cancelled`, `expired`.

**Nội dung chuyển khoản:** tối đa 9 ký tự, dạng `AT` + 7 chữ số.

| | Đường dẫn | Quyền | Việc |
|---|---|---|---|
| PUT | `/staff/appointments/{code}/services` | BS | Ghi `{items: [{service_code, quantity}]}` cho lịch của mình |
| GET | `/staff/payments?date=&status=` | LT | Lịch đã khám, chưa thu hoặc đã thu |
| POST | `/staff/appointments/{code}/payment` | LT | Lập phiếu: `{method, prices?, note?}`; `cash` ghi `paid` ngay |
| GET | `/staff/appointments/{code}/payment` | LT | Phiếu và trạng thái |
| POST | `/staff/appointments/{code}/payment/cancel` | LT | Hủy phiếu `pending` để lập lại |
| GET | `/appointments/{code}/payment` | BN | Xem phiếu, QR, trạng thái của mình |
| POST | `/payments/payos/webhook` | K | Giai đoạn 2 |

**Quy tắc**

- Server tự tính tiền từ `appointment.fee` và `appointment_services`. Dịch vụ `price_from`: lễ tân được nhập giá cao hơn, không thấp hơn.
- Bác sĩ ghi được khi lịch `in_progress`, hoặc `completed` mà chưa có phiếu `pending`/`paid`. Ghi sai thì lễ tân hủy phiếu chưa thu, bác sĩ sửa lại.
- Danh sách chọn của bác sĩ bỏ nhóm "Khám bệnh" để không tính phí khám hai lần.
- Lễ tân chỉ thấy tên dịch vụ và giá, không thấy ghi chú khám. Màn thu phí tự tải lại sau vài giây.
- Không gọi payOS khi đang giữ khóa CSDL: ghi dòng `pending`, gọi payOS, rồi ghi kết quả.
- Chỉ chuyển `paid` khi payOS xác nhận đúng `orderCode` và đủ số tiền.
- Đổi từ QR sang tiền mặt: hủy liên kết payOS trước; payOS báo đã trả thì không thu tiền mặt.
- Phiếu `paid` không sửa, không hủy. Mọi lần thu, hủy phiếu ghi nhật ký.
- Đang `pending` thì hỏi payOS tối đa 1 lần mỗi 5 giây; worker đối soát để đóng trang vẫn được ghi nhận.

## 4. Các bước

| # | Việc | Xong khi |
|---|---|---|
| 0 | Thử payOS thật: tạo liên kết 2000đ, trả, đọc trạng thái, hủy. Kiểm SDK `payos` | Biết đúng tên các trạng thái |
| 1 | Sửa `docs/HOP-DONG-KY-THUAT.md` | Hợp đồng đủ mục 3 |
| 2 | Migration, model, cấu hình, `services/payments.py`, client payOS giả cho test | `tests/g0` qua |
| 3 | Endpoint, worker đối soát, `demo-reset` và xóa tài khoản xử lý bảng mới | Test mới, `tests/g2`, `tests/g7` qua |
| 4 | `openapi_export`, `gen:api`; ô chọn dịch vụ trên `/bs`; trang `/le-tan/thu-phi`; phiếu thu trong chi tiết lịch của người bệnh | `tsc`, eslint, build qua |
| 5 | Sửa câu chữ: thêm "tiền mặt hoặc QR", ghi rõ giá lúc đặt chỉ là phí khám; điều khoản "không thu tiền"; tri thức, `basic.py`, README | `tests/g3`, `evals/run_eval.py` qua |
| 6 | Thử tay bằng 2000đ | Màn lễ tân tự chuyển "Đã thu" |
| 7 (sau) | Webhook khi đã có máy chủ HTTPS: kiểm chữ ký, xử lý lặp, miễn kiểm `Origin` cho đúng một đường dẫn | Có test |

**Kết quả bước 0 (31/12/2026):** gọi thẳng API bằng ba khóa trong `.env` chạy được. Liên kết 2000đ đi từ `PENDING` sang `PAID`, `amountPaid = 2000`, tiền về tài khoản. Chưa thử: hủy, hết hạn, trả thiếu, SDK `payos`.

**Trang kết quả:** vẽ ngay trên màn phiếu thu (hỏi trạng thái rồi đổi sang "Đã thu"). `returnUrl`, `cancelUrl` trỏ về chi tiết lịch, không tin tham số trên URL.

**Test cần có:** bác sĩ khác không ghi được dịch vụ; đã lập phiếu thì không sửa được dịch vụ; lịch chưa `completed` không lập được phiếu; không thu hai lần; người khác xem trả 404; trả thiếu không thành `paid`; payOS lỗi vẫn thu tiền mặt được.

## 5. Cần người làm đồ án

- Tự điền `PAYOS_CLIENT_ID`, `PAYOS_API_KEY`, `PAYOS_CHECKSUM_KEY` vào `.env`. Không gửi vào khung chat.
- Tự trả 2000đ ở bước 0 và 6.

## Nguồn

- [Tài liệu API payOS](https://payos.vn/docs/api/)
- [SDK Python](https://payos.vn/docs/sdks/back-end/python)
- [Kiểm tra chữ ký webhook](https://payos.vn/docs/tich-hop-webhook/kiem-tra-du-lieu-voi-signature)

Các trang đã đọc không nêu: đủ danh sách trạng thái, cách gửi lại webhook, hành vi khi trả sai số tiền. Bước 0 kiểm các điểm này.
