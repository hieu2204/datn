# Hợp đồng kỹ thuật An Tâm

Phiên bản 1, chốt 23/12/2026. Đây là nguồn chuẩn khi code. Thứ tự ưu tiên khi lệch nhau: tài liệu này → `docs/KE-HOACH-THUC-HIEN.md` → `KE-HOACH-TRIEN-KHAI.md` → Figma (Figma chỉ chuẩn về giao diện).

**Bổ sung sau gói 0 (23/12/2026):** tên tham số đường dẫn theo `apps/api/openapi.json` (`{doctor_id}`, `{patient_id}`, `{review_id}`...), không theo `{id}` viết tắt ở mục 8. `updated_at` của `/admin/settings` có thể `null` khi chưa ai sửa. Hàm route dùng comment, không dùng docstring.

**Bổ sung sau kiểm thử (25/12/2026):**
- `POST /auth/register` đặt cookie httpOnly `antam_signup`; `POST /auth/verify-otp` với `purpose=register` phải có cookie đó, thiếu hoặc sai trả `OTP_EXPIRED`. Lý do: chặn người lạ đăng ký đè email đang chờ xác thực.
- Hội thoại chuyển `red` thì giữ chỗ tạo từ chính hội thoại đó bị nhả ngay, nên bỏ `conversation_id` cũng không đặt được. Người dùng vẫn có thể giữ chỗ lại bằng biểu mẫu.
- `POST /appointments` có `conversation_id` mà câu hỏi an toàn chưa trả lời: 400, lỗi ở trường `conversation_id`.
- `use_bhyt=true` với bác sĩ không nhận BHYT: 400, lỗi ở trường `use_bhyt`.
- `POST /me/change-password`: tối đa 5 lần sai trong 15 phút.

**Bổ sung nâng cấp quản trị (25/12/2026):** quản lý tài khoản nhân viên với mật khẩu tạm, nhật ký thao tác, bảng giá, lễ tân hủy hộ, cảnh báo khi ngừng nhận khám một bác sĩ còn lịch. Migration `0003_account_admin`.
- Tài khoản mang mật khẩu tạm (`must_change_password`) chỉ gọi được `GET /me`, `POST /me/change-password` và đăng xuất; gọi khác trả `PASSWORD_CHANGE_REQUIRED`.
- Đặt lại mật khẩu (qua email hoặc do quản trị viên cấp) xóa bộ đếm đăng nhập sai của email đó.
- Máy chủ mới tạo quản trị viên đầu tiên bằng `python -m app.create_admin <email> "<họ tên>"`.
- `python -m app.seed load` chỉ nạp bảng giá khi bảng còn trống, không ghi đè giá quản trị viên đã sửa.

**Bổ sung quy trình chăm sóc (26/12/2026):** migration `0004_care_flow`.
- *Lịch cần xử lý:* lưu ngày nghỉ với `force`, bỏ ca với `force`, thêm ngày lễ, hoặc ngừng nhận khám với `force` thì các lịch `confirmed` bị ảnh hưởng được đặt `needs_action_reason`, `needs_action_at` trong cùng giao dịch; người có tài khoản nhận thư và thông báo `booking_affected` kèm liên kết đổi lịch. Xóa ngày nghỉ, ngày lễ, thêm lại ca hoặc nhận khám lại thì gỡ dấu với lịch không còn lý do nào. Đổi, hủy thành công cũng gỡ dấu.
- Lịch có dấu: worker không tính vắng mặt, không nhắc lịch; bệnh nhân đổi, hủy không vướng hạn 4 giờ và số lần đổi, lần đổi này không tính vào `reschedule_count`. Lịch `doctor_inactive` không tính vào trần 3 lịch sắp tới. Gỡ dấu do hoàn tác thì có thông báo `booking_restored`; check-in gỡ dấu; check-in vẫn được nếu bệnh viện vẫn nhận.
- *Lễ tân đổi hộ:* chiếm ô mới qua `slot_claims` trong cùng giao dịch, cùng bác sĩ, không xét hạn 4 giờ, không tính số lần đổi. Lễ tân hủy được cả lịch `checked_in` (người bệnh bỏ về).
- *Số điện thoại:* đăng ký xong, hồ sơ `self` tạo lần đầu không nhập số thì lấy số tài khoản. Hồ sơ không có số thì nhân viên thấy số tài khoản (đã che). Xem số đầy đủ phải bấm riêng và ghi nhật ký `reveal_phone`.
- *Đồng ý:* đăng ký có hai ô riêng `consent` (điều khoản) và `health_consent` (dữ liệu sức khỏe, là dữ liệu nhạy cảm). Mỗi lần đồng ý hay rút ghi một dòng `consents`.
- *Nhật ký:* tìm lịch, xem danh sách ngày, hàng đợi, danh sách log AI ghi một dòng cho mỗi người mỗi loại trong 10 phút; đặt hộ, đổi hộ, hủy hộ, check-in luôn ghi. `detail` lưu giá trị cũ, mới của cấu hình.
- *Mật khẩu tạm* hết hạn sau 72 giờ; quá hạn thì đăng nhập báo như sai mật khẩu.
- *Phiên nhân viên:* yêu cầu có header `X-User-Idle: 1` không gia hạn `last_seen_at`. Web gửi header này khi 2 phút không có thao tác.
- *Tin mức vàng* được miễn giới hạn lượt chat như mức đỏ. Lỗi CSDL khi xử lý tin mức đỏ vẫn phải trả hướng dẫn 115.
- *Thư thật:* `MAIL_MODE=smtp` cùng `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_SECURITY` (`starttls`/`ssl`/`none`).

Muốn đổi hợp đồng: không tự đổi. Ghi mục "YÊU CẦU ĐỔI KHUNG" trong báo cáo gói việc, người tích hợp quyết.

**Bổ sung thanh toán (31/12/2026):** migration `0006_payments`. Chỉ thu khi lịch đã `completed`, không có hoàn tiền; AI không có tool thanh toán.
- Bác sĩ ghi dịch vụ đã làm (`PUT .../services`) khi lịch `in_progress`, hoặc `completed` mà chưa có phiếu `pending`/`paid`. Không chọn nhóm "Khám bệnh" (phí khám đã lấy từ `appointment.fee`).
- Lễ tân lập phiếu thu; server tự tính tiền. Dịch vụ `price_from` được nhập giá cao hơn, không thấp hơn. Lịch `use_bhyt` nhập tay số tiền người bệnh trả (`bhyt_amount`) kèm `note`.
- Trả bằng tiền mặt hoặc QR payOS. Không có webhook: server và worker hỏi payOS trạng thái. Chỉ chuyển `paid` khi payOS báo `PAID` và đủ tiền. Không gọi payOS khi đang giữ khóa CSDL.
- `orderCode` sinh từ giờ thật cộng số ngẫu nhiên; hạn QR 15 phút tính bằng `clock.real_now()`.
- Mã lỗi mới: `PAYMENT_UNAVAILABLE` (502, không gọi được payOS).

## 1. Môi trường

| Thành phần | Giá trị |
|---|---|
| PostgreSQL | container `antam-db`, image `pgvector/pgvector:pg16` (có sẵn trên máy), `127.0.0.1:15432` → 5432, volume `antam_pgdata`, `mem_limit 512m`, `shared_buffers=128MB`, `max_connections=50` |
| API | FastAPI, `127.0.0.1:8010`, uvicorn **1 worker**, tiền tố `/api/v1` |
| Web | Next.js, `localhost:3100` |
| Worker | `python -m app.worker`, quét mỗi 15 giây |
| CSDL | `antam` (demo), `antam_test_<tên gói>` (test) |

Không dùng 5432, 5433, 8000, 5173. Không có Redis, không có bge-m3. Extension `vector` không bật.

Trình duyệt chỉ gọi `http://localhost:3100/api/v1/...`; `next.config.ts` rewrite `/api/:path*` → `http://127.0.0.1:8010/api/:path*`, `compress: false`. Không có CORS. Nếu gói 0 đo thấy SSE bị gom, thêm Route Handler `apps/web/app/api/v1/chat/messages/route.ts` chuyển tiếp stream; đường dẫn phía trình duyệt không đổi.

### Biến môi trường (`.env` ở gốc dự án, mẫu là `.env.example`)

| Biến | Mặc định | Ghi chú |
|---|---|---|
| `APP_ENV` | `dev` | `dev` / `test` / `production` |
| `DATABASE_URL` | `postgresql+psycopg://antam:<mật khẩu>@127.0.0.1:15432/antam` | |
| `POSTGRES_PASSWORD` | sinh ngẫu nhiên | `start.ps1` sinh khi chưa có `.env` |
| `APP_SECRET` | sinh ngẫu nhiên | HMAC cho OTP |
| `WEB_ORIGIN` | `http://localhost:3100` | dùng để kiểm `Origin` |
| `API_INTERNAL_URL` | `http://127.0.0.1:8010` | Next dùng ở phía máy chủ |
| `COOKIE_SECURE` | `false` | `true` khi HTTPS |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | trống | trống = ẩn đăng nhập Google. Người dùng tự điền |
| `ANTHROPIC_API_KEY` | trống | trống = chế độ cơ bản. Người dùng tự điền |
| `AI_MODEL` | `claude-opus-5-6` | chỉ là giá trị khởi tạo; sau đó đọc `settings` |
| `MAIL_MODE` | `outbox` | `outbox` không gửi thật; `smtp` gửi qua các biến `SMTP_*` |
| `PAYOS_CLIENT_ID`, `PAYOS_API_KEY`, `PAYOS_CHECKSUM_KEY` | trống | trống = chỉ thu tiền mặt. Người dùng tự điền |
| `IP_OTP_LIMIT`, `IP_CHAT_LIMIT` | `60`, `100` | trần gửi mã/đăng ký và trần chat khách theo IP mỗi giờ |
| `PAYOS_TEST_AMOUNT` | trống | số tiền QR thật sự thu khi thử; `production` từ chối khởi động nếu đặt |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_SECURITY` | trống | chỉ dùng khi `MAIL_MODE=smtp`; `SMTP_SECURITY` là `starttls`, `ssl` hoặc `none`. Người dùng tự điền |

`production` từ chối khởi động nếu còn secret mặc định hoặc còn tài khoản mẫu. Không đặt bí mật vào `NEXT_PUBLIC_*`. Không ghi giá trị khóa ra log.

## 2. Quy ước chung

- **Tên:** JSON, cột CSDL, Python dùng `snake_case`. Enum luôn chữ thường. Mã lỗi chữ HOA. URL web tiếng Việt không dấu, URL API tiếng Anh.
- **ID:** `text`. Dữ liệu danh mục dùng slug của seed (`le-minh`, `tim-mach`); còn lại `uuid4().hex`.
- **Giờ:** CSDL `timestamptz` (UTC). API trả ISO có múi giờ Việt Nam: `2026-12-23T09:00:00+07:00`. Ngày là `YYYY-MM-DD` theo giờ Việt Nam. API nhận mọi ISO có múi giờ; thiếu múi giờ → `VALIDATION_ERROR`.
- **Tiền:** số nguyên VND.
- **Phân trang:** query `page` (từ 1), `page_size` (20, tối đa 100). Trả `{items, total, page, page_size}`, viết tắt dưới đây là `Page<T>`.
- **Tìm không dấu:** hàm `app.core.text.fold(s)`: chữ thường, `đ→d`, NFD bỏ dấu, gộp khoảng trắng.
- **Python:** SQLAlchemy 2 **sync**, route là `def` thường (FastAPI tự chạy trong threadpool). Riêng chat là `async`: mọi truy vấn và tool gọi qua `run_in_threadpool`, mỗi lần một session riêng, không giữ kết nối khi chờ model. Pool 10 + 10.
- **Transaction:** hàm trong `services/` **không** `commit`. Route dùng `with db.begin():`; tool AI dùng `with SessionLocal.begin() as db:`. Ném `AppError` thì rollback. Ngoại lệ: tăng số lần nhập sai OTP và đếm `rate_limits` phải commit ở transaction riêng, nếu không lỗi sẽ xóa luôn bộ đếm.
- **Web:** Server Component mặc định; dữ liệu cá nhân gọi ở client bằng TanStack Query. `next build` không được cần API đang chạy (trang danh mục đặt `dynamic = "force-dynamic"`). Không viết mã màu hex, không viết cứng `text-white` trên nút; chỉ dùng biến trong `docs/thiet-ke/tokens.css`.
- **Tệp `.ps1`** chỉ dùng ASCII. Chạy Python với `PYTHONUTF8=1`.
- **Comment và thông báo** bằng tiếng Việt; tên biến, hàm bằng tiếng Anh. Không dùng emoji trong giao diện (Figma dùng icon lucide).
- **Lệnh nặng** (`pytest`, `tsc`, `next build`, `next dev`, Playwright) phải chạy qua `python scripts/heavy.py -- <lệnh>`: khóa file để cả nhóm chỉ có một lệnh nặng tại một thời điểm.

### Đồng hồ (`app/core/clock.py`)

`clock.now(db) -> datetime` = giờ thật + `app_clock.offset_seconds`. Đồng hồ vẫn chạy, chỉ lệch.

| Dùng `clock.now(db)` | Dùng giờ thật `clock.real_now()` |
|---|---|
| ô giờ, giữ chỗ, đặt/đổi/hủy, check-in, vắng mặt, khóa đặt lịch, nhắc hẹn, hạn đánh giá, `created_at` của lịch, sự kiện, thông báo, hộp thư, hội thoại; xóa chat 90 ngày | phiên, OTP, `rate_limits`, `ai_usage`, `audit_logs`, `outbox.next_attempt_at` |

Cấm dùng `now()`, `clock_timestamp()` của SQL và `datetime.now()` trong luật nghiệp vụ. Với thao tác có khóa, gọi `clock.now(db)` **sau** khi đã khóa dòng account. Chỉ lệnh `python -m app.seed demo-reset` đổi độ lệch; không có API đổi giờ. Mọi phản hồi có đếm ngược kèm `server_now`; web tính "hôm nay" và đếm ngược từ `server_now`, không tin đồng hồ máy khách.

## 3. Enum

| Tên | Giá trị |
|---|---|
| `Role` | `patient`, `receptionist`, `doctor`, `admin` |
| `AppointmentStatus` | `confirmed` Đã xác nhận · `checked_in` Đã đến · `in_progress` Đang khám · `completed` Đã khám · `cancelled` Đã hủy · `no_show` Vắng mặt |
| `Channel` | `web` Web · `ai_chat` Trợ lý AI · `counter` Quầy |
| `Relation` | `self` Bản thân · `father` Bố · `mother` Mẹ · `child` Con · `spouse` Vợ/chồng · `other` Khác |
| `Gender` | `male` Nam · `female` Nữ · `other` Khác |
| `Session` (buổi) | `morning` (ô 07:00 đến 11:15) · `afternoon` (ô 13:00 đến 16:45) |
| `LeaveSession` | `morning`, `afternoon`, `full` |
| `DayStatus` | `open` · `no_shift` Không có ca · `leave` Bác sĩ nghỉ · `holiday` Nghỉ lễ · `full` Kín lịch · `past` · `out_of_range` Quá hạn đặt trước |
| `SlotStatus` | `available` · `held` Đang được giữ · `booked` Đã có người đặt · `past` |
| `ReviewStatus` | `pending`, `approved`, `hidden` |
| `OtpPurpose` | `register`, `login`, `reset` |
| `KbKind` | `policy`, `regulation`, `process`, `guide`, `article` |
| `KbStatus` | `approved` · `needs_check` "Cần đối chiếu" · `unreviewed` "Chưa được bác sĩ rà soát" |
| `AiUse` | `cite` trích được · `cite_with_notice` trích kèm nhãn "cần đối chiếu" · `link_only` chỉ dẫn link · `none` không dùng |
| `TriageLevel` | `normal`, `yellow`, `red` |
| `ChatEngine` | `basic` "Chế độ cơ bản" · `claude` |
| `BhytCoverage` | `yes` Có · `no` Không · `depends` Tùy trường hợp |
| `MailKind` | `otp`, `account_exists`, `booking_confirmed`, `booking_rescheduled`, `booking_cancelled`, `remind_24h`, `remind_2h`, `booking_affected` |
| `ActionReason` | `doctor_leave` Bác sĩ nghỉ · `holiday` Nghỉ lễ · `shift_removed` Bác sĩ đổi ca · `doctor_inactive` Bác sĩ ngừng nhận khám |
| `PaymentStatus` | `pending` Chờ trả · `paid` Đã thu · `cancelled` Đã hủy · `expired` Hết hạn |
| `PaymentMethod` | `cash` Tiền mặt · `qr` Chuyển khoản QR |
| `LinkRequestStatus` | `pending`, `approved`, `rejected` |

### Vòng đời lịch hẹn

| Từ → đến | Ai | Điều kiện |
|---|---|---|
| (giữ chỗ) → `confirmed` | bệnh nhân bấm Xác nhận | giữ chỗ còn hạn |
| (không) → `confirmed` | lễ tân đặt hộ | giờ còn trống, tạo trực tiếp, không qua giữ chỗ |
| `confirmed` → `checked_in` | lễ tân | đúng ngày hẹn, `now <= starts_at + 30 phút` |
| `confirmed` → `cancelled` | bệnh nhân | `starts_at - now >= 4 giờ` |
| `confirmed` → `cancelled` | lễ tân | không xét hạn 4 giờ, bắt buộc có lý do; người bệnh có tài khoản nhận thư và thông báo |
| `confirmed` → `no_show` | worker | `now > starts_at + 30 phút` |
| `no_show` → `checked_in` | lễ tân | đúng ngày hẹn, bắt buộc có lý do (đánh vắng nhầm) |
| `checked_in` → `in_progress` | lễ tân, hoặc bác sĩ của lịch | bác sĩ chưa có ca `in_progress` khác |
| `in_progress` → `completed` | bác sĩ của lịch | |

Chuyển khác → `INVALID_STATE`. Gọi hủy lần hai trên lịch đã hủy trả 200 cùng kết quả.

### Ranh giới (đọc số từ `settings`)

| Quy tắc | Nhận | Từ chối |
|---|---|---|
| Giữ 10 phút | `now < expires_at` | `now >= expires_at` |
| Đặt trước 30 ngày | ngày +30 | ngày +31; giờ `starts_at <= now` |
| Hủy/đổi 4 giờ | còn đúng 4:00:00 | 3:59:59 |
| Đổi tối đa 2 lần | lần 2 | lần 3 |
| 3 lịch sắp tới | lịch thứ 3 | thứ 4 |
| 5 hồ sơ | hồ sơ thứ 5 | thứ 6 |
| Vắng mặt | đúng 30:00 vẫn check-in được | 30:01; từ chối check-in dù worker chưa quét |
| Khóa | 2 lần vắng trong 90 ngày | lần thứ 3 → khóa 30 ngày; chỉ xét khi phát sinh lần vắng mới |
| Đánh giá | tới hết ngày thứ 30 sau `completed_at` | ngày 31; chưa khám; lần hai |

- "Lịch sắp tới" = `status = confirmed` và `starts_at > now`, tính theo tài khoản, gồm người thân, **không** tính giữ chỗ.
- Trần 3 lịch, một giữ chỗ và khóa đặt lịch chỉ áp cho bệnh nhân tự đặt. Lễ tân đặt hộ không bị chặn; lịch đặt hộ gắn tài khoản thì vẫn được đếm.
- Tài khoản bị khóa: không giữ chỗ mới (gồm cả giữ để đổi lịch), vẫn đăng nhập, xem và hủy được.
- Mỗi tài khoản một giữ chỗ. Một người khám không có hai lịch cùng giờ.
- Đổi lịch: cùng bác sĩ, giữ nguyên mã lịch. Phí chụp lại lúc đặt theo `doctors.fee`.
- Mã lịch `BK-YYYYMMDD-NNNN`: ngày khám lúc tạo, số lấy từ `booking_counters`. Mã đoán được nên **không** phải quyền truy cập.
- Nhắc 24 giờ/2 giờ: không gửi nếu lịch được tạo hoặc đổi sau mốc nhắc.

## 4. CSDL

Migration Alembic: `0001_init`, `0002_google_sub`, `0003_account_admin`, `0004_care_flow`, `0005`, `0006`, `0007_visits`, `0008_link_requests`. `id` là `text` PK trừ khi ghi khác. `?` = cho phép null. `ts` = `timestamptz`.

| Bảng | Cột |
|---|---|
| `accounts` | id, email (unique, chữ thường), password_hash, google_sub? (unique), full_name, phone?, role, doctor_id? (unique), status (`pending`/`active`/`disabled`), email_verified_at ts?, booking_locked_until ts?, consent_at ts?, consent_version?, ai_consent_at ts?, is_demo bool, must_change_password bool, last_login_at ts?, temporary_password_expires_at ts?, created_at ts |
| `consents` | id, account_id, purpose (`terms`/`health_data`/`ai_claude`), granted bool, version, created_at ts |
| `sessions` | token_hash (PK, SHA-256), account_id, remember bool, created_at, last_seen_at, expires_at |
| `otps` | id, email, purpose, code_hash (HMAC), attempts int, expires_at, used_at?, locked_until?, created_at |
| `rate_limits` | key, window_start ts, count int; PK (key, window_start) |
| `patients` | id, account_id?, full_name, relation, dob date, gender, phone?, bhyt_masked?, created_by?, deleted_at?, created_at |
| `departments` | id, name, short_name, group_name, location, description, symptoms text[], sort_order int, search_text |
| `doctors` | id, name, title, display_name, gender, department_id, years_experience int, position, focus text[], fee int, accepts_bhyt bool, photo_url?, bio, career jsonb, education jsonb, room, rating numeric(2,1), rating_sum numeric, review_count int, rating_distribution jsonb, active bool, search_text |
| `doctor_shifts` | id, doctor_id, weekday smallint (1 = thứ Hai … 7 = Chủ nhật), session; unique (doctor_id, weekday, session) |
| `doctor_leaves` | id, doctor_id, date, session (`LeaveSession`), reason, created_by?, created_at; unique (doctor_id, date, session) |
| `holidays` | date (PK), name |
| `services` | code (PK), group_name, name, price int, price_from bool, note?, bhyt (`BhytCoverage`), sort_order |
| `settings` | key (PK), value jsonb, updated_by?, updated_at |
| `app_clock` | id int (luôn 1), offset_seconds bigint, worker_seen_at ts? |
| `slot_claims` | doctor_id, starts_at ts, hold_id (unique), account_id?, appointment_id?, for_appointment_id? (giữ để đổi lịch), expires_at ts? (null = đã đặt), created_at; PK (doctor_id, starts_at) |
| `appointments` | id, code (unique), hold_id? (unique), patient_id, account_id?, doctor_id, department_id, starts_at, ends_at, status, channel, reason?, use_bhyt bool, fee int, reschedule_count int, remind_email bool, qr_token (unique), conversation_id?, doctor_note?, cancel_reason?, created_by?, created_at, updated_at, scheduled_at (lúc đặt hoặc đổi gần nhất), checked_in_at?, started_at?, completed_at?, cancelled_at?, needs_action_reason? (`doctor_leave`/`holiday`/`shift_removed`/`doctor_inactive`), needs_action_at? |
| `appointment_events` | id, appointment_id, type (`created`/`rescheduled`/`cancelled`/`checked_in`/`started`/`completed`/`no_show`), from_status?, to_status, actor_id?, actor_role?, hold_id? (unique), data jsonb, at ts |
| `appointment_services` | id, appointment_id, service_code, name, price int, quantity int, created_by?, created_at; unique (appointment_id, service_code) |
| `payments` | id, appointment_id, items jsonb, amount int, charge_amount int, method, status, note?, order_code bigint? (unique), payment_link_id?, qr_code?, bin?, account_number?, account_name?, description?, expires_at?, checked_at?, paid_at?, created_by?, created_at; unique (appointment_id) WHERE status IN (`pending`, `paid`) |
| `visit_results` | appointment_id (PK), diagnosis, advice, prescription jsonb, updated_by?, updated_at |
| `link_requests` | id, patient_id, account_id, status (`LinkRequestStatus`), requested_by, requested_at, decided_by?, decided_at?, reject_reason?; unique (patient_id) khi `pending` |
| `booking_counters` | date (PK), last_no int |
| `outbox` | id, kind, to_email, subject, html, text, dedupe_key (unique), status (`pending`/`sent`/`failed`), attempts int, next_attempt_at, sent_at?, is_secret bool (OTP), account_id?, appointment_id?, created_at |
| `notifications` | id, account_id, kind, title, body, link?, dedupe_key (unique), read_at?, created_at |
| `reviews` | id, doctor_id, appointment_id? (unique), account_id?, rating int, criteria jsonb, comment, author_label, visit_date date, status, moderated_by?, moderated_at?, created_at |
| `kb_documents` | id, title, kind, status, ai_use, source_label, sources jsonb, summary, body_md, slug? (unique, chỉ `article`), department_id?, read_minutes?, image_url?, updated_at, updated_by? |
| `kb_chunks` | id, document_id, position int, heading, content, search_text, ai_use, embedding vector(384)? (pgvector; trống khi không có mô hình) |
| `conversations` | id, account_id?, guest_id?, title, triage_level, triage_pending bool, state jsonb, engine, model?, prompt_version, created_at, updated_at |
| `messages` | id, conversation_id, seq int, role (`user`/`assistant`), content (đã che), payload jsonb, raw_content jsonb? (khối Claude, giữ nguyên), client_message_id?, engine?, stop_reason?, created_at; unique (conversation_id, seq), (conversation_id, client_message_id) |
| `tool_logs` | id, conversation_id, message_id?, name, input jsonb, output jsonb, ok bool, error_code?, latency_ms int, created_at |
| `ai_usage` | id, conversation_id?, account_id?, model, input_tokens, output_tokens, cache_read_tokens, cache_write_tokens, cost_usd numeric(10,6), status (`reserved`/`settled`/`failed`), created_at |
| `audit_logs` | id, actor_id, actor_role, action, entity, entity_id, detail jsonb?, created_at |

Tìm tri thức: từ khóa (BM25) đủ căn cứ thì dùng luôn; chưa đủ thì trộn thứ hạng với độ gần nghĩa (`multilingual-e5-small` chạy tại chỗ, thư mục `EMBED_MODEL_DIR`, mặc định `models/e5-small`), và chỉ coi là trả lời được khi cosine ≥ 0,88. Thiếu mô hình thì chỉ dùng từ khóa. Đoạn `ai_use = none` không bao giờ có vector.

**Ràng buộc bắt buộc**
- `slot_claims`: `CHECK (mod(extract(epoch from starts_at)::bigint, 900) = 0)`; unique `(account_id) WHERE expires_at IS NOT NULL`.
- `appointments`: unique `(doctor_id, starts_at) WHERE status <> 'cancelled'`; unique `(patient_id, starts_at) WHERE status <> 'cancelled'`; unique `(doctor_id) WHERE status = 'in_progress'`.

**Dữ liệu nhạy cảm:** không thu CCCD. Số thẻ BHYT đầy đủ chỉ nhận trong request, lưu ngay dạng che `DN40xxxxxxxxx21` (4 ký tự đầu, 2 cuối). `phone` lưu đủ để lễ tân tra cứu nhưng API chỉ trả `phone_masked` dạng `09xx xxx 678`. Log ứng dụng không ghi thân yêu cầu, lý do khám, nội dung chat.

### `settings`

| Khóa | Mặc định | | Khóa | Mặc định |
|---|---|---|---|---|
| `booking.hold_minutes` | 10 | | `ai.model` | theo `AI_MODEL` |
| `booking.book_ahead_days` | 30 | | `ai.effort` | `"low"` |
| `booking.max_reschedules` | 2 | | `ai.monthly_budget_usd` | 20 |
| `booking.change_cancel_min_hours` | 4 | | `ai.warn_percent` | 80 |
| `booking.no_show_after_minutes` | 30 | | `ai.daily_budget_usd` | 2 |
| `booking.no_show_lock_count` | 3 | | `ai.claude_turns_per_user_day` | 20 |
| `booking.no_show_lock_window_days` | 90 | | `ai.allow_guest` | true |
| `booking.no_show_lock_days` | 30 | | `ai.allow_booking` | true |
| `booking.max_upcoming` | 3 | | `ai.retention_days` | 90 |
| `booking.max_patient_profiles` | 5 | | `email.sender_name` | `"Bệnh viện An Tâm"` |
| `booking.review_window_days` | 30 | | `email.reply_to` | `"hotro@antam.example"` |
| `booking.slot_minutes` | 15, **chỉ đọc** | | | |

Đọc qua `app.core.settings_store.get(db, key)`, không cache quá một request, để đổi trong admin có tác dụng ngay.

### Thứ tự khóa khi đặt lịch

account `FOR UPDATE` → `clock.now(db)` → doctor `FOR SHARE` → `slot_claims`. Gặp `40P01` thì chạy lại cả transaction đúng 1 lần.

```sql
INSERT INTO slot_claims (doctor_id, starts_at, hold_id, account_id, for_appointment_id, expires_at, created_at)
VALUES (...)
ON CONFLICT (doctor_id, starts_at) DO UPDATE
  SET hold_id = excluded.hold_id, account_id = excluded.account_id, appointment_id = NULL,
      for_appointment_id = excluded.for_appointment_id, expires_at = excluded.expires_at, created_at = excluded.created_at
  WHERE slot_claims.expires_at <= :now
RETURNING hold_id;   -- 0 dòng → SLOT_TAKEN
```

- *Giữ:* đang giữ đúng giờ đó và còn hạn → trả lại giữ chỗ cũ, **không gia hạn**. Đang giữ giờ khác còn hạn: `replace=false` → `HOLD_EXISTS`; `replace=true` → xóa giữ cũ rồi chiếm giờ mới trong cùng transaction (thua thì rollback, giữ cũ còn nguyên).
- *Xác nhận:* `hold_id` đã có lịch **của chính tài khoản đó** → trả lại lịch (200). Ngược lại kiểm hạn, ca, nghỉ, khóa, trần 3 lịch, người khám → tạo lịch, sự kiện, outbox, thông báo → claim đặt `expires_at = NULL`, `appointment_id`.
- *Đổi:* giờ mới lấy từ giữ chỗ có `for_appointment_id`; cập nhật lịch, xóa claim cũ cùng transaction.
- *Hủy:* xóa claim. *Thêm ngày nghỉ:* khóa doctor `FOR UPDATE`.

SQL trên chưa chạy thử; gói 2 phải chứng minh bằng test đồng thời.

## 5. Phiên, CSRF, quyền

- Cookie phiên `antam_session`: token 32 byte ngẫu nhiên, `HttpOnly; SameSite=Lax; Path=/`, thêm `Secure` theo `COOKIE_SECURE`. Bệnh nhân 12 giờ, `remember=true` 30 ngày. Nhân viên 8 giờ, nghỉ 30 phút hết phiên, bỏ qua `remember`. Đăng nhập sinh token mới; đổi mật khẩu hủy mọi phiên khác.
- Cookie khách `antam_guest` (HttpOnly, 30 ngày): định danh hội thoại của khách.
- Mọi yêu cầu khác GET: `Origin` phải bằng `WEB_ORIGIN` và thân là JSON (hoặc không có thân); sai → 403 `CSRF_FAILED`. GET không đổi dữ liệu.
- Mật khẩu Argon2id, ít nhất 8 ký tự, có chữ và số.
- OTP 6 số, hạn 10 phút, dùng một lần, gửi lại sau 60 giây, sai 5 lần khóa mã của email + mục đích đó 15 phút. Nhân viên không dùng OTP email.
- Đăng nhập Google: OpenID Connect, luồng mã ủy quyền có `state`, `nonce`, PKCE; máy chủ tự đổi mã. Chỉ nhận email đã xác thực thuộc Gmail hoặc Google Workspace. Tài khoản khớp theo `google_sub`, chưa có thì theo email rồi gắn lại. Email mới hoặc đang `pending`: chỉ tạo tài khoản sau khi đồng ý điều khoản, mật khẩu và tên của lần đăng ký dở bị thay. Nhân viên không dùng Google. Phiên 12 giờ.
- Cookie `antam_google_flow` (10 phút) và `antam_google_signup` (15 phút): HttpOnly, SameSite=Lax, ký HMAC. `?google=` nhận `da-huy`, `het-han`, `khong-ho-tro`, `khong-dung-duoc`, `loi`.
- Phản hồi đăng ký, gửi OTP, đăng nhập sai không tiết lộ email có tồn tại hay không.
- Quyền khai báo ở `app/core/permissions.py`: mỗi route có đúng một `require(...)`. Test duyệt `app.routes`; route chưa khai báo → đỏ.
- Khách → 401 `UNAUTHENTICATED`; sai vai trò → 403 `FORBIDDEN`; dữ liệu của người khác → **404** `NOT_FOUND`.
- Nhân viên mở hồ sơ bệnh nhân, admin mở log chat → ghi `audit_logs`.

Ký hiệu quyền dưới đây: **K** mọi người kể cả khách · **BN** bệnh nhân · **LT** lễ tân · **BS** bác sĩ · **AD** admin · **TK** mọi người đã đăng nhập.

| Giới hạn tần suất | Mức |
|---|---|
| Đăng nhập | 5 lần sai / 15 phút / email |
| Gửi OTP | 5 / giờ / email |
| Giữ chỗ | 10 / 10 phút / tài khoản |
| Chat | khách 10 / giờ / cookie, cộng trần 200 / giờ cho mọi khách; tài khoản 30 / giờ |
| Tin mức đỏ, vàng | miễn giới hạn trên; trần riêng mỗi giờ: khách 30, mọi khách 1000, tài khoản 60. Vượt trần vẫn trả hướng dẫn cấp cứu và khóa đặt lịch, chỉ không lưu tin |

Đăng nhập và nhập mã đếm theo (email, IP) kèm trần riêng theo email; gửi mã, đăng ký và chat khách có thêm trần theo IP (`IP_OTP_LIMIT`, `IP_CHAT_LIMIT`). Bản triển khai chỉ tin địa chỉ do Caddy chuyển tiếp. Bật/tắt trong test bằng `RATE_LIMIT_ENABLED` (mặc định `true`). Luật cấp cứu chạy **trước** giới hạn chat.

## 6. Lỗi

Thân lỗi luôn là `{"code": "...", "message": "câu tiếng Việt cho người dùng", "details": {}}`.

| HTTP | Mã | `details` |
|---|---|---|
| 400 | `VALIDATION_ERROR` | `{fields: {tên_trường: "thông báo"}}` (thay 422 của FastAPI) |
| 400 | `OTP_INVALID` | `{attempts_left}` |
| 400 | `OTP_EXPIRED` | |
| 429 | `OTP_LOCKED` | `{retry_after}` giây |
| 400 | `RESET_TOKEN_INVALID` | |
| 400 | `GOOGLE_EXPIRED` | |
| 401 | `UNAUTHENTICATED` | |
| 401 | `SESSION_EXPIRED` | có cookie nhưng hết hạn |
| 401 | `INVALID_CREDENTIALS` | |
| 403 | `FORBIDDEN`, `CSRF_FAILED` | |
| 403 | `PASSWORD_CHANGE_REQUIRED` | |
| 403 | `ACCOUNT_LOCKED` | `{locked_until}`: chỉ khóa đặt lịch |
| 404 | `NOT_FOUND` | |
| 409 | `SLOT_TAKEN` | `{suggestions: SlotRef[]}`, tối đa 3 giờ gần nhất cùng bác sĩ |
| 409 | `SLOT_UNAVAILABLE` | `{day_status}`: ngoài ca, nghỉ, lễ, quá 30 ngày, đã qua |
| 409 | `HOLD_EXISTS` | `{hold: Hold}` |
| 409 | `HOLD_EXPIRED` | |
| 409 | `LIMIT_UPCOMING` | `{limit}` |
| 409 | `LIMIT_PROFILES` | `{limit}` |
| 409 | `PATIENT_BUSY` | `{code}` lịch trùng giờ |
| 409 | `PATIENT_IN_USE` | xóa hồ sơ còn lịch sắp tới |
| 409 | `TOO_LATE` | `{min_hours}` |
| 409 | `MAX_RESCHEDULES` | `{limit}` |
| 409 | `INVALID_STATE` | `{status}` |
| 409 | `DOCTOR_BUSY` | `{code}` ca đang khám |
| 409 | `CHECKIN_WRONG_DAY`, `CHECKIN_TOO_LATE` | `{starts_at}` |
| 409 | `REVIEW_NOT_ALLOWED` | `{reason: "not_completed" \| "expired" \| "already"}` |
| 409 | `LEAVE_CONFLICT` | `{appointments: AffectedAppointment[]}` |
| 502 | `PAYMENT_UNAVAILABLE` | |
| 409 | `CONVERSATION_LOCKED` | hội thoại mức đỏ, không giữ chỗ được |
| 403 | `CHAT_GUEST_DISABLED` | |
| 429 | `RATE_LIMITED` | `{retry_after}` |
| 500 | `INTERNAL` | |
| 501 | `NOT_IMPLEMENTED` | khung của gói 0, không được còn khi nghiệm thu |

Hết ngân sách AI **không** phải lỗi: chat rơi về chế độ cơ bản. Lỗi chung cho mọi endpoint cần đăng nhập (401, 403, `VALIDATION_ERROR`, `INTERNAL`) không nhắc lại bên dưới. Bảng câu chữ theo mã nằm một chỗ: `apps/web/lib/errors.ts`.

## 7. Kiểu dữ liệu dùng chung

```ts
type Iso = string; type DateStr = string;            // xem mục 2
interface DeptBrief   { id: string; name: string; location: string }
interface DoctorBrief { id: string; display_name: string; title: string; photo_url: string | null; room: string; fee: number; department: DeptBrief }
interface SlotRef     { doctor_id: string; starts_at: Iso; time: string /* "09:00" */ }

interface Department { id: string; name: string; short_name: string; group: string; location: string; description: string; symptoms: string[]; doctor_count: number }
interface DoctorCard extends DoctorBrief { name: string; gender: Gender; years_experience: number; position: string; focus: string[]; accepts_bhyt: boolean; rating: number; review_count: number; next_slots: SlotRef[] /* tối đa 5, xem GET /doctors */; next_slots_date: DateStr | null }
interface DoctorDetail extends DoctorCard { bio: string; career: {from: number; to: number | null; title: string}[]; education: {year: number; degree: string; school: string}[]; rating_distribution: Record<"1"|"2"|"3"|"4"|"5", number>; criteria_avg: Criteria | null; shifts: {weekday: number; session: Session}[]; same_department: DoctorBrief[] }
interface Criteria { chuyen_mon: number; thai_do: number; giai_thich: number; thoi_gian_cho: number }  // 1..5
interface Review { id: string; rating: number; criteria: Criteria; comment: string; author_label: string; visit_date: DateStr; status: ReviewStatus }

interface Slot { starts_at: Iso; time: string; session: Session; status: SlotStatus; held_by_me: boolean }
interface Day  { date: DateStr; weekday: number; status: DayStatus; note: string | null /* "Bác sĩ nghỉ", "Tết Dương lịch"... */; available_count: number; slots: Slot[] }
interface Hold { hold_id: string; doctor: DoctorBrief; starts_at: Iso; ends_at: Iso; expires_at: Iso; server_now: Iso; fee: number; for_appointment_code: string | null }

interface Me { id: string; email: string; full_name: string; phone_masked: string | null; role: Role; doctor_id: string | null; booking_locked_until: Iso | null; ai_consent: boolean; unread_notifications: number; google_linked: boolean; must_change_password: boolean; home_path: string /* "/tai-khoan", "/le-tan", "/bs", "/quan-tri" */ }
interface Patient { id: string; full_name: string; relation: Relation; dob: DateStr; age: number; gender: Gender; phone_masked: string | null; bhyt_masked: string | null; upcoming_count: number }

interface Appointment {
  code: string; status: AppointmentStatus; channel: Channel; starts_at: Iso; ends_at: Iso;
  doctor: DoctorBrief; patient: Patient; reason: string | null; use_bhyt: boolean; fee: number;
  reschedule_count: number; max_reschedules: number; remind_email: boolean;
  created_at: Iso; checked_in_at: Iso | null; completed_at: Iso | null; cancelled_at: Iso | null; cancel_reason: string | null;
  qr_token: string | null;                 // chỉ khi confirmed
  can_cancel: boolean; can_reschedule: boolean; blocked_reason: string | null; needs_action_reason: ActionReason | null; // mã lỗi, ví dụ "TOO_LATE"
  can_review: boolean; review: Review | null;
  timeline: { key: "created"|"email_sent"|"remind_24h"|"remind_2h"|"check_in"|"completed"|"cancelled"|"no_show"; state: "done"|"current"|"upcoming"|"skipped"; at: Iso | null }[];
}
interface StaffAppointment {
  code: string; status: AppointmentStatus; channel: Channel; starts_at: Iso; ends_at: Iso; doctor: DoctorBrief;
  patient: { id: string; full_name: string; gender: Gender; age: number; phone_masked: string | null; bhyt_masked: string | null };
  reason: string | null;                   // lễ tân luôn nhận null
  doctor_note: string | null;              // chỉ bác sĩ của lịch
  needs_action_reason: ActionReason | null;
  use_bhyt: boolean; checked_in_at: Iso | null; started_at: Iso | null; completed_at: Iso | null;
  allowed_actions: ("check_in" | "cancel" | "reschedule" | "start" | "note" | "complete" | "restore_arrival" | "excuse_no_show")[];  // đã tính theo vai trò và giờ
}
interface AffectedAppointment { code: string; starts_at: Iso; patient_name: string; phone_masked: string | null }
interface ServiceLine { service_code: string | null; name: string; price: number; quantity: number; price_from: boolean }  // null = phí khám
interface Payment { status: PaymentStatus; method: PaymentMethod; amount: number; note: string | null; created_at: Iso; paid_at: Iso | null;
  qr: { qr_code: string; bin: string; account_number: string; account_name: string; description: string; amount: number; seconds_left: number } | null }
interface PaymentView { code: string; patient_name: string; use_bhyt: boolean; lines: ServiceLine[]; amount: number; payment: Payment | null; qr_enabled: boolean; can_void: boolean; amount_received: number }
// StaffAppointment có thêm: services: ServiceLine[]; payment_status: PaymentStatus | null; can_edit_services: boolean; no_show_excused: boolean
// Appointment có thêm: notify_earlier: boolean
```

QR: web vẽ bằng `qrcode.react`, nội dung `ANTAM:<qr_token>`. Ghi chú bác sĩ không trả cho bệnh nhân trong đợt này.

## 8. Endpoint

Mọi đường dẫn có tiền tố `/api/v1`. "→" là thân trả về. Mã thành công 200 trừ khi ghi khác. 204 không có thân.

### 8.1 Danh mục (gói 1, `routers/catalog.py`)

| | Đường dẫn | Quyền | Yêu cầu → trả về · lỗi riêng |
|---|---|---|---|
| GET | `/health` | K | → `{status: "ok" \| "degraded", db: boolean, worker: boolean, server_now: Iso}`; CSDL hỏng trả 503 cùng thân; `worker` sai khi quá 60 giây không quét |
| GET | `/hospital` | K | → `{name, type, address, hotline, emergency, email, hours: {weekday, saturday, sunday, emergency}, note, policies: {hold_minutes, book_ahead_days, max_reschedules, change_cancel_min_hours, no_show_after_minutes, no_show_lock: {count, window_days, lock_days}, max_upcoming_per_account, max_patient_profiles, review_window_days, payment}, stats: {doctors, departments, reviews, rating}, server_now}`; `policies` đọc từ `settings` |
| GET | `/media/doctors/{file_name}` | K | ảnh bác sĩ đã tải lên (`image/webp`), lưu ở `UPLOAD_DIR` (mặc định `uploads/`) · `NOT_FOUND` |
| GET | `/departments?q=` | K | → `{items: Department[]}` |
| GET | `/departments/{id}` | K | → `Department & {doctors: DoctorCard[]}` · `NOT_FOUND` |
| GET | `/doctors` | K | query: `q`, `department_id`, `date`, `session`, `title_group` (nhiều: `gs`,`ts`,`ths`,`ck`,`bs`), `gender` (nhiều), `fee_band` (nhiều: `lt250`,`250to400`,`gt400`), `accepts_bhyt`, `sort` (`earliest` mặc định, `rating`, `experience`, `fee_asc`), `page`, `page_size` → `Page<DoctorCard>`. Có `date`: chỉ giữ bác sĩ còn giờ trống ngày (buổi) đó, `next_slots` thuộc ngày đó. Không có: `next_slots` là ngày `open` gần nhất trong 7 ngày |
| GET | `/doctors/{id}` | K | → `DoctorDetail` · `NOT_FOUND` |
| GET | `/doctors/{id}/slots?from=&to=` | K | tối đa 31 ngày, mặc định 7 ngày từ hôm nay → `{doctor: DoctorBrief, slot_minutes: 15, book_until: DateStr, days: Day[], server_now}` |
| GET | `/doctors/{id}/reviews?rating=&page=` | K | chỉ `approved` → `Page<Review>` |
| GET | `/services?q=` | K | → `{groups: {name: string, items: {code, name, price, price_from, note, bhyt}[]}[]}` |
| GET | `/articles?department_id=&page=` | K | → `Page<{slug, title, summary, image_url, department: DeptBrief \| null, read_minutes, updated_at, review_status: KbStatus}>` |
| GET | `/articles/{slug}` | K | → như trên + `{body_md, sources: {title, ref \| null}[]}` · `NOT_FOUND` |
| GET | `/guides/{id}` | K | `id`: `bhyt-2025`, `quy-trinh-kham`, `chinh-sach-an-tam` → `{id, title, body_md, status: KbStatus, sources: {title, ref \| null}[], updated_at}` (bỏ các mục `ai_use = none`) · `NOT_FOUND` |

### 8.2 Tài khoản (gói 1, `routers/auth.py`, `me.py`, `patients.py`)

`OtpSent` = `{email: string, expires_in: number, resend_after: number}` (giây).

| | Đường dẫn | Quyền | Yêu cầu → trả về · lỗi riêng |
|---|---|---|---|
| POST | `/auth/register` | K | `{full_name, email, phone, password, consent: true, health_consent: true}` → 202 `OtpSent`. Thiếu đồng ý → `VALIDATION_ERROR`. Email đã có: vẫn 202, thư `account_exists` |
| POST | `/auth/send-otp` | K | `{email, purpose}` → 202 `OtpSent` · `OTP_LOCKED`, `RATE_LIMITED` |
| POST | `/auth/verify-otp` | K | `{email, purpose, code, remember?: boolean}` → `{me: Me \| null, reset_token: string \| null}`; `register`/`login` đặt cookie, `reset` trả token hạn 10 phút · `OTP_INVALID`, `OTP_EXPIRED`, `OTP_LOCKED` |
| POST | `/auth/login` | K | chỉ bệnh nhân. `{email, password, remember: boolean}` → `{me: Me}` · `INVALID_CREDENTIALS` (cả khi là tài khoản nhân viên), `RATE_LIMITED` |
| POST | `/auth/staff/login` | K | chỉ lễ tân, bác sĩ, admin. `{email, password}` → `{me: Me}` · `INVALID_CREDENTIALS` (cả khi là tài khoản bệnh nhân), `RATE_LIMITED` |
| POST | `/auth/logout` | K | → 204 |
| POST | `/auth/reset-password` | K | `{reset_token, new_password}` → 204 · `RESET_TOKEN_INVALID` |
| GET | `/auth/google` | K | → `{enabled: boolean, signup: {email, full_name} \| null}`; `signup` là danh tính Google đang chờ đồng ý điều khoản |
| GET | `/auth/google/start?next=` | K | → 302 sang Google, đặt cookie `antam_google_flow`. Chưa cấu hình → về `/dang-nhap?google=loi` |
| GET | `/auth/google/callback?code=&state=&error=` | K | → 302: đã có tài khoản → đăng nhập, về `next`; người mới → `/dang-ky/google`; lỗi → `/dang-nhap?google=<lý do>` |
| POST | `/auth/google/complete` | K | `{full_name, phone, consent: true, health_consent: true}` → `{me: Me}` · `GOOGLE_EXPIRED` |
| GET | `/me` | K | → `{me: Me \| null, server_now}` (khách nhận `null`, không 401) |
| PATCH | `/me` | TK | `{full_name?, phone?}` → `{me: Me}` |
| POST | `/me/change-password` | TK | `{current_password, new_password}` → 204 · `INVALID_CREDENTIALS` |
| POST | `/me/ai-consent` | BN | `{accepted: boolean}` → `{me: Me}` |
| POST | `/me/delete` | BN | `{password}` → 204, xóa cookie. Ẩn danh tài khoản và hồ sơ; xóa hội thoại, thư, thông báo, mã xác thực, nội dung đánh giá; giữ lịch đã khám và điểm đánh giá · `INVALID_CREDENTIALS`, `VALIDATION_ERROR` khi còn lịch chưa khám, `RATE_LIMITED` |
| GET | `/me/export` | BN | → JSON `{account, patients, appointments, reviews, conversations}` (mỗi lịch kèm `services`, `payments`, và `result` khi đã khám), `Content-Disposition: attachment` |
| GET | `/patients` | BN | → `{items: Patient[], limit: number}` |
| POST | `/patients` | BN | `{full_name, relation, dob, gender, phone?: string \| null, bhyt_number?: string \| null}` → 201 `Patient` · `LIMIT_PROFILES` |
| PATCH | `/patients/{id}` | BN | các trường trên, đều tùy chọn → `Patient` · `NOT_FOUND` |
| DELETE | `/patients/{id}` | BN | → 204 (xóa mềm; không xóa được `self`) · `PATIENT_IN_USE`, `INVALID_STATE` |

Đăng ký xong tạo sẵn hồ sơ `self`; `dob` và `gender` chưa có thì hồ sơ này chưa được tạo, người dùng nhập ở bước 3 của đặt lịch (`relation` mặc định `self` nếu chưa có hồ sơ nào).

### 8.3 Đặt lịch (gói 2, `routers/holds.py`, `appointments.py`, `notifications.py`)

| | Đường dẫn | Quyền | Yêu cầu → trả về · lỗi riêng |
|---|---|---|---|
| POST | `/holds` | BN | `{doctor_id, starts_at, replace?: false, for_appointment_code?: string \| null}` → 201 `Hold` (200 nếu là giữ chỗ cũ) · `SLOT_TAKEN`, `SLOT_UNAVAILABLE`, `HOLD_EXISTS`, `LIMIT_UPCOMING`, `ACCOUNT_LOCKED`, `RATE_LIMITED`; khi đổi lịch: `NOT_FOUND`, `TOO_LATE`, `MAX_RESCHEDULES`, `INVALID_STATE`, không kiểm `LIMIT_UPCOMING`, bác sĩ phải trùng |
| GET | `/holds/current` | BN | → `{hold: Hold \| null, server_now}` |
| DELETE | `/holds/{hold_id}` | BN | → 204 (đã hết cũng 204) |
| POST | `/appointments` | BN | `{hold_id, patient_id, reason?: string \| null (≤500), use_bhyt: boolean, remind_email: boolean, policy_accepted: true, conversation_id?: string \| null}` → 201 `Appointment` (200 nếu đã xác nhận trước đó) · `HOLD_EXPIRED`, `SLOT_UNAVAILABLE`, `LIMIT_UPCOMING`, `ACCOUNT_LOCKED`, `PATIENT_BUSY`, `CONVERSATION_LOCKED`, `NOT_FOUND`. `conversation_id` của chính tài khoản → `channel = ai_chat`, không có → `web` |
| GET | `/appointments?tab=&page=` | BN | `tab`: `upcoming` (confirmed, checked_in, in_progress) mặc định, `completed`, `cancelled` (cancelled, no_show) → `Page<Appointment> & {counts: {upcoming, completed, cancelled}, server_now}` |
| GET | `/appointments/{code}` | BN | → `Appointment & {server_now}` · `NOT_FOUND` |
| POST | `/appointments/{code}/cancel` | BN | `{reason?: string \| null}` → `Appointment` · `TOO_LATE`, `INVALID_STATE` |
| POST | `/appointments/{code}/reschedule` | BN | `{hold_id}` → `Appointment` · `HOLD_EXPIRED`, `TOO_LATE`, `MAX_RESCHEDULES`, `PATIENT_BUSY`, `INVALID_STATE` |
| GET | `/appointments/{code}/payment` | BN | phiếu thu của lịch mình → `PaymentView` (chưa lập phiếu thì `lines` rỗng) · `NOT_FOUND` |
| GET | `/appointments/{code}/result` | BN | → `{result: VisitResult \| null}`, chỉ có khi đã khám xong · `NOT_FOUND` |
| PUT | `/appointments/{code}/notify-earlier` | BN | `{enabled}` → `Appointment`; chỉ bật khi `confirmed` · `INVALID_STATE` |
| GET | `/appointments/{code}/queue` | BN | lượt khám của mình → `{status: AppointmentStatus, ahead: number \| null, room: string, server_now}`; `ahead` là số người của cùng bác sĩ đang chờ trước mình cộng người đang khám, null khi chưa `checked_in`; không trả tên ai · `NOT_FOUND` |
| POST | `/appointments/{code}/review` | BN | (gói 1, `routers/reviews.py`) `{rating, criteria: Criteria, comment (≤500)}` → 201 `Review` (`pending`) · `REVIEW_NOT_ALLOWED` |
| GET | `/notifications?page=` | BN | → `Page<{id, kind, title, body, link: string \| null, read: boolean, created_at}> & {unread: number}` |
| POST | `/notifications/read` | BN | `{ids?: string[]}` (bỏ trống = tất cả) → `{unread: number}` |

### 8.4 Nhân viên (gói 2, `routers/staff.py`)

`DayStats` = `{total, by_channel: {web, ai_chat, counter}, confirmed, checked_in, in_progress, completed, no_show, cancelled}`; `total` không tính `cancelled`.

| | Đường dẫn | Quyền | Yêu cầu → trả về · lỗi riêng |
|---|---|---|---|
| GET | `/staff/appointments?date=&doctor_id=&status=&page=` | LT, BS | `date` mặc định hôm nay; bác sĩ chỉ thấy lịch của mình → `Page<StaffAppointment> & {stats: DayStats, date, server_now, unfinished}`; `unfinished` là ca đang khám từ ngày trước của bác sĩ |
| POST | `/staff/appointments/search` | LT | `{q}` mã lịch, SĐT hoặc họ tên (POST để SĐT không vào URL) → `{items: StaffAppointment[]}`, tối đa 20 |
| GET | `/staff/appointments/{code}` | LT, BS | → `StaffAppointment`, ghi audit · `NOT_FOUND` |
| POST | `/staff/appointments` | LT | đặt hộ: `{doctor_id, starts_at, patient_id?: string, new_patient?: {full_name, dob, gender, phone, bhyt_number?}, reason?, use_bhyt}` (đúng một trong hai) → 201 `StaffAppointment` · `SLOT_TAKEN`, `SLOT_UNAVAILABLE`, `PATIENT_BUSY` |
| POST | `/staff/check-in` | LT | `{qr_token?: string, code?: string}` (đúng một; bỏ tiền tố `ANTAM:`) → `StaffAppointment` · `NOT_FOUND`, `CHECKIN_WRONG_DAY`, `CHECKIN_TOO_LATE`, `INVALID_STATE` |
| POST | `/staff/appointments/{code}/cancel` | LT | `{reason (3..500)}` → `StaffAppointment` · `INVALID_STATE` (chỉ khi `confirmed` hoặc `checked_in`; đã hủy thì trả lại kết quả cũ) |
| POST | `/staff/appointments/{code}/reschedule` | LT | `{starts_at, reason (3..500)}` → `StaffAppointment`; chỉ khi `confirmed`; trùng giờ cũ trả lại lịch, không đổi gì · `SLOT_TAKEN`, `SLOT_UNAVAILABLE`, `PATIENT_BUSY`, `INVALID_STATE`, `NOT_FOUND` |
| GET | `/staff/attention` | LT | lịch cần xử lý: từ hôm nay (gần nhất trước), rồi lịch đã qua ngày chưa đóng (gồm `checked_in` từ ngày trước) → `{items: StaffAppointment[]}`, tối đa 200 |
| POST | `/staff/patients/{patient_id}/phone` | LT | → `{phone: string \| null}` số đầy đủ, luôn ghi nhật ký `reveal_phone` · `NOT_FOUND` |
| POST | `/staff/appointments/{code}/start` | LT, BS | → `StaffAppointment` · `DOCTOR_BUSY`, `INVALID_STATE` |
| PUT | `/staff/appointments/{code}/note` | BS | `{doctor_note (≤2000)}` → `StaffAppointment` · `INVALID_STATE` (chỉ khi `in_progress`) |
| POST | `/staff/appointments/{code}/complete` | BS | `{doctor_note}` → `StaffAppointment` · `INVALID_STATE` |
| PUT | `/staff/appointments/{code}/services` | BS | `{items: {service_code, quantity (1..20)}[]}` thay toàn bộ → `StaffAppointment` · `INVALID_STATE` |
| GET | `/staff/payments?date=&unpaid=` | LT | lịch khám, hoàn thành hoặc thu trong ngày (`unpaid=true`: chưa thu trong 60 ngày) → `{items: {appointment: StaffAppointment, amount, payment: Payment \| null}[], date, qr_enabled}` |
| GET | `/staff/appointments/{code}/payment` | LT | → `PaymentView` · `NOT_FOUND` |
| POST | `/staff/appointments/{code}/payment` | LT | `{method, prices?: {mã: giá}, bhyt_amount?, note?}` → 201 `PaymentView`; `cash` ghi `paid` ngay, đang có QR chờ thì `qr` trả lại phiếu cũ · `INVALID_STATE`, `PAYMENT_UNAVAILABLE` |
| POST | `/staff/appointments/{code}/payment/cancel` | LT | hủy QR đang chờ (đã trả thì trả về phiếu `paid`) → `PaymentView` · `PAYMENT_UNAVAILABLE`, `INVALID_STATE` khi khách đã trả một phần |
| POST | `/staff/appointments/{code}/payment/void` | LT | `{reason (3..300)}` hủy phiếu **tiền mặt** thu trong ngày → `PaymentView` · `INVALID_STATE` |
| GET | `/staff/appointments/{code}/result` | BS | → `{result: VisitResult \| null, can_edit}` · `NOT_FOUND` |
| PUT | `/staff/appointments/{code}/result` | BS | `{diagnosis, advice, prescription: {name, dose, quantity, instruction}[]}`; khi đang khám hoặc trong 24 giờ sau khi hoàn thành; bỏ trống hết thì xóa → như GET · `INVALID_STATE` |
| GET | `/staff/appointments/{code}/history` | BS | → `{items: PastVisit[]}`, tối đa 10 lần khám xong trước đó của người này với chính bác sĩ, ghi audit |
| POST | `/staff/patients/{patient_id}/link` | LT | `{email}` gửi yêu cầu nối hồ sơ quầy vào tài khoản, chờ quản trị duyệt → `StaffPatientDetail` · `VALIDATION_ERROR` |
| PATCH | `/staff/patients/{patient_id}` | LT | `{full_name?, dob?, gender?, phone?, bhyt_number?}` sửa hồ sơ chưa thuộc tài khoản → `StaffPatientDetail` (có `can_edit`, `pending_link`) · `INVALID_STATE`, `VALIDATION_ERROR` |
| POST | `/staff/appointments/{code}/arrived` | LT | `{reason (3..500)}` đưa lịch đánh vắng nhầm trong ngày về đã đến → `StaffAppointment` · `INVALID_STATE`, `CHECKIN_WRONG_DAY` |
| POST | `/staff/appointments/{code}/excuse-no-show` | LT | `{reason (3..500)}` lần vắng này không tính vào khóa đặt lịch → `StaffAppointment` · `INVALID_STATE` |
| GET | `/admin/link-requests?status=pending&page=` | AD | → `Page<LinkRequestOut>` = `{id, status, patient, account, requested_by_name, requested_at, decided_at, reject_reason}` |
| POST | `/admin/link-requests/{request_id}/approve` | AD | gắn hồ sơ và lịch, báo người bệnh → `LinkRequestOut` · `NOT_FOUND`, `INVALID_STATE`, `VALIDATION_ERROR` |
| POST | `/admin/link-requests/{request_id}/reject` | AD | `{reason (3..300)}` → `LinkRequestOut` · `NOT_FOUND`, `INVALID_STATE` |
| DELETE | `/staff/patients/{patient_id}/link` | LT | Gỡ hồ sơ do quầy đã nối nhầm; `StaffPatientDetail.can_unlink` cho biết gỡ được |
| POST | `/staff/accounts/lookup` | LT | `{email}` → `{full_name}`, để đối chiếu trước khi nối |
| GET | `/staff/queue?doctor_id=` | LT | → `{items: {doctor: DoctorBrief, current: StaffAppointment \| null, waiting: StaffAppointment[], remaining_confirmed: number}[], server_now}`; `waiting` = `checked_in`, xếp theo giờ hẹn rồi giờ đến |
| POST | `/staff/patients/search` | LT | `{q}` → `{items: {id, full_name, dob, age, gender, phone_masked, bhyt_masked, has_account: boolean, upcoming_count}[]}`, tối đa 20, ghi audit |
| GET | `/staff/patients/{id}` | LT | → phần tử trên + `{appointments: StaffAppointment[]}`, ghi audit · `NOT_FOUND` |
| GET | `/staff/doctors-schedule?date=&department_id=` | LT | → `{date, items: {doctor: DoctorBrief, day: Day, booked_count: number}[]}` |
| GET | `/staff/my-week?from=` | BS | → `{from, to, days: {date, weekday, status: DayStatus, note, appointments: StaffAppointment[]}[], server_now}` |

### 8.5 Admin (gói 1, `routers/admin.py`)

| | Đường dẫn | Quyền | Yêu cầu → trả về · lỗi riêng |
|---|---|---|---|
| GET | `/admin/overview?days=7` | AD | → `{from, to, appointments: {total, ai_chat, no_show}, by_day: {date, web, ai_chat, counter, closed: boolean}[], ai: {conversations, tool_calls, tool_errors, avg_latency_ms, unanswered, cost_usd, monthly_budget_usd}, recent_tools: {at, name, ok, error_code, latency_ms}[], kb: {id, title, chunk_count, status, ai_use}[]}` |
| GET | `/admin/revenue?days=7` | AD | → `{from, to, cash, qr, total, receipts, unpaid, by_day: {date, cash, qr}[], voided_count, voided_amount, voided: {code, amount, method, paid_at, reason}[]}` (days 1..90, theo ngày thu; phiếu đã hủy không tính vào tổng) |
| GET | `/admin/settings` | AD | → `{booking: {hold_minutes, book_ahead_days, max_reschedules, change_cancel_min_hours, no_show_after_minutes, no_show_lock_count, no_show_lock_window_days, no_show_lock_days, max_upcoming, max_patient_profiles, review_window_days, slot_minutes}, ai: {model, effort, monthly_budget_usd, warn_percent, daily_budget_usd, claude_turns_per_user_day, allow_guest, allow_booking, retention_days, has_api_key: boolean, month_cost_usd, model_options: string[]}, email: {sender_name, reply_to, sent_7d, failed_7d}, updated_at}` |
| PUT | `/admin/settings` | AD | `{booking?: {...}, ai?: {...}, email?: {...}}` chỉ gửi trường cần đổi; các trường `slot_minutes`, `has_api_key`, `month_cost_usd`, `model_options`, `sent_7d`, `failed_7d` bị từ chối → như GET, ghi audit |
| GET | `/admin/reviews?status=pending&page=` | AD | → `Page<Review & {doctor: DoctorBrief, created_at}>` |
| PATCH | `/admin/reviews/{id}` | AD | `{status: "approved" \| "hidden"}` → phần tử trên. Vào/ra `approved` cập nhật `review_count`, `rating_sum`, `rating`, `rating_distribution` |
| GET | `/admin/doctors?q=&department_id=&page=` | AD | → `Page<DoctorBrief & {active, accepts_bhyt, shifts: {weekday, session}[], upcoming_leaves: Leave[]}>` với `Leave = {id, date, session, reason}` |
| POST | `/admin/departments` | AD | `{name, short_name, group, location, description, symptoms: string[]}` → 201 `Department`; `id` sinh từ tên · `VALIDATION_ERROR` khi trùng tên |
| PATCH | `/admin/departments/{id}` | AD | các trường trên, đều tùy chọn → `Department` · `NOT_FOUND`. Không xóa khoa |
| POST | `/admin/doctors` | AD | `{name, title, gender, department_id, years_experience, position, focus: string[], fee, accepts_bhyt, room, bio}` → 201 phần tử của `GET /admin/doctors`; chưa có ca và ảnh; `title` thuộc `GS.TS.BS`, `PGS.TS.BS`, `TS.BS`, `ThS.BS`, `BS.CKII`, `BS.CKI`, `BS` |
| PATCH | `/admin/doctors/{id}` | AD | `{fee?, accepts_bhyt?, active?, bio?, name?, title?, department_id?, position?, focus?, room?, force?: false}` → phần tử trên · `LEAVE_CONFLICT` nếu đổi `active` thành false khi còn lịch sắp tới mà `force` là false |
| PUT | `/admin/doctors/{id}/photo` | AD | `{image}` (base64 của JPG, PNG, WebP; web thu nhỏ trước khi gửi) → phần tử trên. Máy chủ nén lại thành WebP (cạnh dài nhất 900 px), xóa ảnh tải lên cũ · `VALIDATION_ERROR`, `NOT_FOUND` |
| PUT | `/admin/doctors/{id}/shifts` | AD | `{shifts: {weekday, session}[], force?: false}` → phần tử trên · `LEAVE_CONFLICT` nếu bỏ ca còn lịch sắp tới mà `force` là false |
| POST | `/admin/doctors/{id}/leaves/preview` | AD | `{date, session}` → `{affected: AffectedAppointment[]}` |
| POST | `/admin/doctors/{id}/leaves` | AD | `{date, session, reason, force?: false}` → 201 `Leave` · `LEAVE_CONFLICT`. `force=true` lưu ngày nghỉ, **không** tự hủy lịch |
| DELETE | `/admin/doctors/{id}/leaves/{leave_id}` | AD | → 204 |
| GET | `/admin/holidays` | AD | → `{items: {date, name}[]}` |
| POST | `/admin/holidays` | AD | `{date, name}` → 201 `{date, name, affected_count}` |
| DELETE | `/admin/holidays/{date}` | AD | → 204 |
| GET | `/admin/services` | AD | → `{items: AdminService[]}` với `AdminService = {code, group_name, name, price, price_from, note, bhyt}` |
| POST | `/admin/services` | AD | `{code (chữ hoa, số, gạch nối), group_name, name, price, price_from?, note?, bhyt}` → 201 `AdminService` |
| PATCH | `/admin/services/{code}` | AD | `{name?, price?, price_from?, note?, bhyt?}` → `AdminService` · `NOT_FOUND` |
| DELETE | `/admin/services/{code}` | AD | → 204 · `NOT_FOUND` |
| GET | `/admin/accounts?q=&role=&status=&page=` | AD | `q` theo tên hoặc email → `Page<AdminAccount>` với `AdminAccount = {id, email, full_name, phone_masked, role, doctor_id, doctor_name, status, must_change_password, booking_locked_until, upcoming_count, last_login_at, created_at, is_self}` |
| POST | `/admin/accounts` | AD | chỉ tạo nhân viên: `{email, full_name, phone?, role, doctor_id?}`; bác sĩ bắt buộc có `doctor_id` chưa gắn tài khoản nào → 201 `{account: AdminAccount, temporary_password}`; mật khẩu tạm chỉ trả một lần |
| PATCH | `/admin/accounts/{account_id}` | AD | `{full_name?, phone?}` → `AdminAccount` · `NOT_FOUND` |
| POST | `/admin/accounts/{account_id}/disable` | AD | → `AdminAccount`; hủy mọi phiên và giữ chỗ, **không** hủy lịch đã đặt · `FORBIDDEN` khi tự khóa mình |
| POST | `/admin/accounts/{account_id}/enable` | AD | → `AdminAccount` |
| POST | `/admin/accounts/{account_id}/reset-password` | AD | chỉ nhân viên → `{account, temporary_password}`, hủy mọi phiên · `FORBIDDEN` với bệnh nhân hoặc chính mình |
| POST | `/admin/accounts/{account_id}/unlock-booking` | AD | gỡ khóa đặt lịch do vắng mặt → `AdminAccount` |
| GET | `/admin/audit-logs?entity=&actor_id=&days=7&page=` | AD | → `Page<{id, at, actor_id, actor_name, actor_role, action, entity, entity_id, target_name, detail: object \| null}>`; không trả tên bệnh nhân |
| GET | `/admin/outbox?page=` | AD | → `Page<{id, kind, to_email, subject, status, attempts, created_at, sent_at, is_secret}>`; **không** trả nội dung |

### 8.6 Trợ lý AI (gói 3, `routers/chat.py`, `admin_ai.py`)

| | Đường dẫn | Quyền | Yêu cầu → trả về · lỗi riêng |
|---|---|---|---|
| GET | `/chat/status` | K | → `{engine: ChatEngine, reason: "no_key" \| "no_consent" \| "budget" \| "user_limit" \| null, needs_consent: boolean, guest_allowed: boolean, booking_allowed: boolean, suggestions: string[]}` |
| POST | `/chat/messages` | K, BN | thân và SSE ở mục 9; nhân viên → 403 |
| GET | `/chat/conversations` | K, BN | theo tài khoản hoặc cookie khách → `{items: {id, title, triage_level, updated_at}[]}`, 30 mục mới nhất |
| GET | `/chat/conversations/{id}` | K, BN | → `{id, title, triage_level, triage_pending, locked: boolean, messages: ChatMessage[]}` · `NOT_FOUND` |
| DELETE | `/chat/conversations/{id}` | K, BN | → 204 |
| POST | `/triage/check` | K | `{text (≤500)}` → `{level: TriageLevel, message: string \| null}`; biểu mẫu dùng cho ô "Lý do khám", chỉ cảnh báo, không chặn; không lưu nội dung |
| GET | `/admin/kb` | AD | → `{items: {id, title, kind, status, ai_use, chunk_count, updated_at}[]}` |
| GET | `/admin/kb/{id}` | AD | → phần tử trên + `{body_md, source_label, chunks: {id, heading, content, ai_use}[]}` |
| POST | `/admin/kb` | AD | `{title, kind, status, ai_use, source_label, body_md}` → 201 như GET chi tiết |
| PUT | `/admin/kb/{id}` | AD | các trường trên, tùy chọn → như GET chi tiết; cắt lại đoạn trong cùng transaction |
| DELETE | `/admin/kb/{id}` | AD | → 204 |
| POST | `/admin/kb/search` | AD | `{q}` → `{items: {document_id, title, heading, content, score, answered: boolean}[]}` |
| GET | `/admin/ai-logs?q=&result=&days=7&page=` | AD | `result`: `all`, `tool_error`, `red`, `booked` → `Page<{id, title, who: string, engine, turns, tool_calls, tool_errors, triage_level, created_at}>` |
| GET | `/admin/ai-logs/{id}` | AD | ghi audit → `{id, title, who, engine, model, effort, turns, tool_calls, tool_errors, input_tokens, output_tokens, cost_usd, booked_code: string \| null, items: ({type: "message", role, content, at} \| {type: "tool", name, input, output, ok, error_code, latency_ms, at})[]}`; nội dung đã che |

### 8.7 Chỉ ở `APP_ENV=dev` (gói 1, `routers/dev.py`; route không được đăng ký ở môi trường khác)

| | Đường dẫn | Quyền | Trả về |
|---|---|---|---|
| GET | `/dev/mailbox?email=&page=` | K | `Page<{id, kind, to_email, subject, created_at, status}>` |
| GET | `/dev/mailbox/{id}` | K | phần tử trên + `{html, text}` |
| GET | `/dev/clock` | K | `{now, real_now, offset_seconds}` |

Hai route `/dev/mailbox` chỉ trả khi yêu cầu tới từ localhost, và chỉ dùng cho test tự động: khi `MAIL_MODE=smtp` chúng trả 404. Web không có trang xem thư.

## 9. Chat SSE

**Yêu cầu** `POST /chat/messages`

```ts
{ conversation_id: string | null,      // null = tạo mới
  client_message_id: string,           // uuid do web sinh; gửi lại cùng id không tạo tin mới
  text: string,                        // 1..1000 ký tự; khi có action vẫn gửi câu hiển thị
  action?: null
    | { type: "select_slot", doctor_id: string, starts_at: Iso, replace?: boolean }
    | { type: "triage_answer", value: "yes" | "no" }
    | { type: "select_department", department_id: string }
    | { type: "select_doctor", doctor_id: string } }
```

Lỗi trước khi mở stream trả JSON như mục 6 (`VALIDATION_ERROR`, `NOT_FOUND`, `RATE_LIMITED`, `CHAT_GUEST_DISABLED`, 403). Sau đó `200 text/event-stream`, header `Cache-Control: no-cache, no-transform`, `X-Accel-Buffering: no`. Web đọc bằng `fetch` + `ReadableStream`, dừng bằng `AbortController`.

Mỗi sự kiện: `event: <tên>\ndata: <JSON một dòng>\n\n`. Mỗi 15 giây gửi dòng `: ping`.

| Sự kiện | `data` |
|---|---|
| `meta` (luôn đầu tiên) | `{conversation_id, message_id, title, engine: ChatEngine, notice: "no_key" \| "no_consent" \| "budget" \| "user_limit" \| "claude_error" \| null}` |
| `status` | `{tool: string \| null, text: string}` ví dụ "Đang tìm giờ trống" |
| `delta` | `{text}`: văn bản thuần, web không render HTML hay ảnh ngoài |
| `sources` | `{items: {document_id, title, heading, notice: string \| null, href: string \| null}[]}` |
| `card` | một trong các kiểu dưới |
| `emergency` | `{title, message, steps: string[], hotline: "1900 0000", call: "115", calls: ["115", "113"]}`; web làm một nút gọi cho mỗi số trong `calls` → web bỏ mọi thẻ đặt lịch của lượt này |
| `error` | `{code, message}`, sau đó vẫn có `done` |
| `done` (luôn cuối cùng) | `{message_id, stop_reason: "end" \| "emergency" \| "error" \| "limit", triage_level, locked: boolean}` |

```ts
type Card =
 | { type: "departments", items: { id, name, location, reason: string }[] }
 | { type: "doctors", items: DoctorCard[] }
 | { type: "slots", doctor: DoctorBrief, days: Day[] /* tối đa 4 ngày, chỉ ô available */ }
 | { type: "booking", hold: Hold, patient_id: string | null, reason: string | null }
 | { type: "appointments", items: Appointment[] }
 | { type: "triage", question: string, options: [{value: "yes", label}, {value: "no", label}] }
 | { type: "login", message: string }                         // khách muốn giữ chỗ
 | { type: "hold_exists", hold: Hold, wanted: SlotRef }       // hỏi trước khi bỏ chỗ đang giữ
interface ChatMessage { id: string; role: "user" | "assistant"; content: string; created_at: Iso; engine: ChatEngine | null; sources: SourceItem[]; cards: Card[]; emergency: EmergencyData | null }
```

Thẻ `booking`: web gọi `POST /appointments` kèm `conversation_id`. **Chỉ nút Xác nhận tạo lịch; không có tool đặt, đổi, hủy.** Thẻ `appointments` đọc trạng thái mới nhất bằng `GET /appointments/{code}`; nút Đổi lịch (giữ chỗ rồi Xác nhận) và Hủy lịch (hộp xác nhận) mở ngay trong chat, do người dùng bấm và gọi thẳng API lịch hẹn.

### Thứ tự xử lý mỗi lượt
1. Che SĐT, CCCD 12 số, mã thẻ BHYT, email (giữ mã `BK-...`), trước khi lưu và trước khi gửi.
2. Luật cấp cứu (`app/ai/redflags.py`), chạy trước giới hạn tần suất.
3. Giới hạn tần suất → chọn engine (có khóa, đã đồng ý, còn ngân sách ngày và tháng, chưa quá 20 lượt Claude/ngày; thiếu một điều → `basic`).
4. Engine và tool → lọc đầu ra → ghi `messages`, `tool_logs`, `ai_usage`.

| Mức | Hành vi |
|---|---|
| `red` | sự kiện `emergency` cố định, không gọi model. Hội thoại **khóa đặt lịch vĩnh viễn**; muốn đặt thì mở cuộc trò chuyện mới hoặc dùng biểu mẫu. Người dùng vẫn hỏi tiếp được, câu trả lời luôn nhắc 115 hoặc 113 |
| `yellow` | thẻ `triage`; chưa trả lời thì máy chủ từ chối `hold_slot`. "Có" → `red`; "Không" → tiếp tục |
| `normal` | bình thường |

"Co giật" đang xảy ra → `red`; tiền sử nêu rõ đã khỏi → `yellow`. "Đau ngực khi leo cầu thang" → `yellow`. Tin có dấu so mẫu có dấu; tin không dấu so mẫu không dấu kèm ngữ cảnh.

### Tool (dùng chung cho hai engine)
`suggest_departments(symptoms)`, `search_knowledge(query)`, `find_doctors(department_id?, name?, date?, session?)`, `get_service_price(query)`, `get_available_slots(doctor_id, date_from?, date_to?)`, `hold_slot(doctor_id, starts_at)`, `get_my_appointments()`, `flag_emergency(reason)`. Không tool nào nhận mã người dùng. `hold_slot` chỉ khi người dùng đã nêu rõ giờ, gọi `create_hold(..., replace=False)`.

### Nhánh Claude
Truyền `api_key` tường minh từ `.env`; trống thì không tạo client. `AsyncAnthropic(...).messages.stream(...)`, vòng lặp tool tự viết, tối đa 5 vòng, `output_config={"effort": ...}`. Không gửi `temperature`, `budget_tokens`, không tắt `thinking`, không ép `tool_choice`. Tool `strict: true`, chỉ chạy khi `stop_reason == "tool_use"`. Gửi lại nguyên `response.content`; lịch sử chỉ nối thêm; mỗi hội thoại ghim model, phiên bản prompt và danh sách tool. Ngày giờ gửi bằng tin `role: "system"` sau tin người dùng, không nằm trong system prompt. `refusal`, `schema_enforcement_failed`, lỗi mạng, 429, quá giờ → bỏ phản hồi, trả bằng engine `basic`, `notice = "claude_error"`. `model_options`: `claude-opus-5-6`, `claude-opus-5-5`, `claude-sonnet-5-6`, `claude-haiku-5-5`. Người làm gói 3 đọc skill `claude-api` trước khi viết phần này.

### Tìm tri thức
BM25 không dấu (từ đơn + cặp từ) trong Python trên các đoạn `ai_use` khác `none`, đọc từ CSDL. Trả lời khi đủ điểm **và** đủ tỷ lệ từ khóa khớp; không đủ → nói không có thông tin, đưa hotline. Đoạn `link_only` chỉ sinh nguồn có `href`, không trích nội dung. Giá, bác sĩ, giờ chỉ lấy từ tool CSDL.

| Tài liệu | `status` | `ai_use` |
|---|---|---|
| `03-chinh-sach-an-tam`, `04-huong-dan-chon-chuyen-khoa`, `05-lich-nghi-le` (hai tệp sau tạo mới) | `approved` | `cite` |
| `01-bhyt-2025` (mục 4 → `none`), `02-quy-trinh-kham-benh` | `needs_check` | `cite_with_notice` |
| 6 bài `articles/` | `unreviewed` | `link_only` |

## 10. Hàm nội bộ dùng chung giữa các gói

Gói 0 tạo sẵn các hàm này với đúng chữ ký, thân ném `NotImplementedError`; chủ sở hữu viết thân.

```python
# app/services/booking.py: gói 2
list_days(db, doctor_id, date_from, date_to, account_id=None) -> list[DayOut]
list_days_bulk(db, doctor_ids, date_from, date_to) -> dict[str, list[DayOut]]
create_hold(db, actor, doctor_id, starts_at, *, replace=False, for_appointment_code=None) -> tuple[HoldOut, bool]  # bool: tạo mới
get_current_hold(db, actor) -> HoldOut | None
confirm_hold(db, actor, hold_id, patient_id, *, reason, use_bhyt, remind_email, conversation_id=None) -> tuple[AppointmentOut, bool]
list_my_appointments(db, actor, tab, page, page_size) -> AppointmentPage
to_appointment_out(db, appointment, now) -> AppointmentOut
# app/mail/__init__.py: gói 2
enqueue(db, kind, to_email, context: dict, dedupe_key, *, account_id=None, appointment_id=None, is_secret=False) -> None
# app/services/notifications.py: gói 2
notify(db, account_id, kind, title, body, link, dedupe_key) -> None
# app/services/catalog.py: gói 1
search_doctors(db, filters: DoctorFilter) -> DoctorPage
search_services(db, q) -> list[ServiceOut]
list_departments(db, q=None) -> list[DepartmentOut]
# app/ai/kb.py: gói 3
load_all(db) -> int             # nạp an-tam-data/knowledge vào kb_documents, kb_chunks
# app/ai/redflags.py: gói 3
check(text, history=()) -> TriageResult   # level, matched, message
is_conversation_locked(db, conversation_id, account_id) -> bool  # confirm_hold gọi
# app/core: gói 0
clock.now(db); clock.real_now(); settings_store.get(db, key); text.fold(s); masking.mask_phone(s); masking.mask_bhyt(s)
rate_limit.hit(key, limit, window_seconds); audit.log(db, actor, action, entity, entity_id)
permissions.require(*roles) / public(); errors.AppError(code, message=None, details=None)
```

`context` của thư: `otp` → `{code, purpose, expires_minutes}`; `account_exists` → `{full_name}`; các thư lịch hẹn → `{appointment: AppointmentOut, old_starts_at?}`. Mẫu `remind_2h` không có nút đổi/hủy. `dedupe_key`: `confirmed:{id}`, `rescheduled:{id}:{hold_id}`, `cancelled:{id}`, `remind24:{id}:{starts_at}`, `remind2:{id}:{starts_at}`, `otp:{otp_id}`.

## 11. Route web

Tệp trong `apps/web/app`. Nhóm thư mục cho biết chủ sở hữu.

| Nhóm (gói) | Route |
|---|---|
| `(public)` (4) | `/`, `/chuyen-khoa`, `/chuyen-khoa/[id]`, `/bac-si`, `/bac-si/[id]`, `/bac-si/[id]/danh-gia`, `/bang-gia`, `/cam-nang`, `/cam-nang/[slug]`, `/huong-dan/bhyt`, `/huong-dan/quy-trinh`, `/ho-tro`, `/dieu-khoan`, `/bao-mat` |
| `(auth)` (7) | `/dang-nhap?next=&google=` (bệnh nhân), `/nhan-vien/dang-nhap?next=` (lễ tân, bác sĩ, admin), `/dang-ky`, `/dang-ky/google?next=`, `/xac-thuc-otp?email=&muc-dich=`, `/quen-mat-khau`, `/dat-lai-mat-khau`, `/nhan-vien/doi-mat-khau` |
| `(account)` (4) | `/tai-khoan` (tổng quan), `/tai-khoan/lich-hen`, `/tai-khoan/lich-hen/[ma]`, `/tai-khoan/lich-hen/[ma]/danh-gia`, `/tai-khoan/ho-so`, `/tai-khoan/thong-bao`, `/tai-khoan/cai-dat` |
| `(booking)` (5) | `/dat-lich?buoc=&khoa=&bac-si=&ngay=&gio=`, `/dat-lich/thanh-cong/[ma]`, `/tai-khoan/lich-hen/[ma]/doi-lich`, `/tro-ly?c=&q=` |
| `(staff)` (6) | `/le-tan`, `/le-tan/can-xu-ly`, `/le-tan/hang-doi`, `/le-tan/check-in`, `/le-tan/dat-ho`, `/le-tan/tra-cuu`, `/le-tan/thu-phi`, `/le-tan/lich-bac-si`, `/bs`, `/bs/tuan`, `/quan-tri`, `/quan-tri/bac-si`, `/quan-tri/bang-gia`, `/quan-tri/tai-khoan`, `/quan-tri/danh-gia`, `/quan-tri/tri-thuc`, `/quan-tri/log-ai`, `/quan-tri/nhat-ky`, `/quan-tri/noi-ho-so`, `/quan-tri/cai-dat` |
| gói 0 | `layout.tsx`, `not-found.tsx`, `error.tsx`, `/ui` |

Tham số email trong `/xac-thuc-otp` giữ ở `sessionStorage`, không đưa lên URL; URL chỉ có `muc-dich`. Liên kết giữa các gói chỉ đi qua URL trên. Từ hồ sơ bác sĩ sang đặt lịch: `/dat-lich?buoc=2&bac-si=<id>&ngay=<YYYY-MM-DD>&gio=<HH:mm>`. Lý do khám chỉ nằm trong bộ nhớ, không ghi `localStorage` hay URL.

`data-testid` bắt buộc: `slot-{HHmm}`, `hold-countdown`, `confirm-booking`, `appointment-code`, `chat-input`, `chat-send`, `ai-booking-card`, `ai-appointment-reschedule`, `confirm-reschedule`, `ai-emergency`, `ai-triage-yes`, `ai-triage-no`, `ai-mode-badge`, `checkin-input`, `checkin-submit`, `action-check-in`, `action-start`, `action-complete`, `doctor-note`, `review-submit`, `review-approve`, `setting-hold-minutes`, `settings-save`, `nav-count`, `attention-list`, `reveal-phone`, `patient-phone`, `action-cancel`, `action-reschedule`, `reschedule-dialog`, `reschedule-submit`, `note-status`, `note-leave-dialog`, `staff-logout`, `pending-reviews`, `audit-changes`, `service-picker`, `payment-cash`, `payment-qr`, `payment-cancel`, `payment-status`, `payment-void`, `billing-unpaid`, `visit-result`, `result-editor`, `result-save`, `past-visits`, `link-account`, `unlink-account`, `revenue`, `revenue-voided`, `payment-received`, `unfinished-visit`, `complete-services`, `action-restore-arrival`, `action-excuse-no-show`, `edit-patient`, `link-pending`, `link-requests`, `link-approve`, `link-reject`.

**Client chung (gói 0):** `lib/api/schema.d.ts` sinh từ `apps/api/openapi.json` bằng `openapi-typescript`, không khai lại kiểu; `lib/api/client.ts` có `api.get/post/put/patch/del` và ném `ApiError {code, message, details, status}`; `lib/api/sse.ts` có `streamChat(body, {onEvent, signal})`; `lib/errors.ts`, `lib/format.ts` (`formatDate`, `formatTime`, `formatMoney`, `formatWeekday`, luôn múi giờ `Asia/Ho_Chi_Minh`), `lib/labels.ts` (nhãn enum), `lib/session.tsx` (`useMe()`).

**Giao diện:** nội dung rộng tối đa 1344px, lề 48px ở 1440 (đo trên ảnh màn hình; ghi chú 1200px đã cũ). Nền AI dùng `--ai-from/--ai-via/--ai-to`, không dùng `--gradient-ai`. Phải có "Ảnh minh họa do AI tạo" và "Đồ án tốt nghiệp, dữ liệu minh họa" ở chân trang.

## 12. Dữ liệu và tài khoản demo

Tệp `an-tam-data/seed/accounts.json` (gói 1). Mật khẩu: **xem seed**.

| ID | Email | Vai trò | Dùng để |
|---|---|---|---|
| `acc-an` | `an.nguyen@example.com` | bệnh nhân | kịch bản chính; hồ sơ `p-an`, `p-hoa`, `p-khang` |
| `acc-binh` | `binh.tran@antam.example` | bệnh nhân | cửa sổ thứ hai, tranh giờ 09:00 |
| `acc-khoa` | `khoa.le@antam.example` | bệnh nhân | bị khóa đặt lịch (3 lần vắng) |
| `acc-du` | `du.pham@antam.example` | bệnh nhân | đủ 3 lịch sắp tới |
| `acc-letan` | `letan@antam.example` | lễ tân | Thu Trà, Quầy 1 |
| `acc-bs-minh` | `bs.minh@antam.example` | bác sĩ | `doctor_id = le-minh` |
| `acc-bs-lan` | `bs.lan@antam.example` | bác sĩ | `doctor_id = nguyen-lan`, thử quyền chéo |
| `acc-admin` | `admin@antam.example` | admin | |

Lệnh (chạy trong `apps/api`):
- `python -m app.seed catalog`: nạp khoa, bác sĩ, bảng giá, ngày lễ, tri thức, không nạp tài khoản mẫu; chạy được ở `production`.
- `python -m app.seed load`: nạp danh mục, tài khoản, tri thức; chạy lại nhiều lần không lỗi, không xóa giao dịch.
- `python -m app.seed demo-reset`: chỉ khi `APP_ENV=dev` và CSDL tên `antam`. Đặt đồng hồ về **07:40** của ngày gần nhất (từ hôm nay) mà Lê Minh có ca sáng và không phải ngày lễ, xóa giao dịch, nạp lại.
- `python -m app.testdb antam_test_<tên>`: tạo lại CSDL test; từ chối tên không bắt đầu bằng `antam_test_`.
- `python an-tam-data/tools/validate_seed.py` (từ gốc): 0 lỗi mới được nạp.

Trạng thái sau `demo-reset`:
- `acc-an` có đúng **1** lịch sắp tới: `p-khang` với BS Nguyễn Lan lúc 08:30, ca sáng gần nhất cách ít nhất 7 ngày, đã đổi 1/2 lần; 1 lịch đã khám trong 30 ngày qua, chưa đánh giá (`p-hoa`, TS.BS Phạm Quang); 1 lịch đã hủy.
- Lê Minh hôm đó có 7 đến 8 lịch: 2 đã khám (07:00, 07:15), 1 đã đến (08:00), còn lại đã xác nhận. **09:00 trống**, không có ca `in_progress`.
- `booking_counters` của ngày đó = 41, nên lịch An đặt trong demo mang số `-0042` như Figma. Vì vậy không nạp sẵn `BK-20261215-0042`.
- Vài lịch của bác sĩ khác trong ngày, gồm 1 đã hủy, 1 vắng mặt, 1 đặt tại quầy.

Sửa dữ liệu: ngày sinh theo Figma (An 12/03/1992, Hoa 05/08/1965, Khang 20/01/2020); phí theo bác sĩ, nhóm giá "Khám bệnh" đặt `price_from = true`; `KB-TQ` → `no`; `MAT-THILUC`, `RHM-NHORK` → `depends`; 82 đánh giá sai ca lùi về ngày có ca, không gọi thêm `random`; `leave` mẫu chuyển sang ngày Lê Minh có ca, cách ngày demo ít nhất 7 ngày; "co giật" ở khoa Thần kinh đổi thành "tiền sử co giật"; `holidays.json` có 01/01/2027 (Tết Dương lịch).
