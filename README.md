# Bệnh viện An Tâm

Web đặt lịch khám bệnh có trợ lý AI. Đồ án tốt nghiệp.

> Bệnh viện, bác sĩ, người bệnh và đánh giá đều là dữ liệu minh họa; ảnh do AI tạo. Không dùng cho khám chữa bệnh thật.

![Trang chủ](docs/images/trang-chu.webp)

## Chức năng

| Người dùng | Làm được gì |
|---|---|
| **Khách, bệnh nhân** | Tìm bác sĩ theo khoa, giá, ngày; đăng nhập bằng email hoặc Google; đặt lịch 4 bước có giữ chỗ 10 phút; đổi, hủy lịch; quản lý hồ sơ người thân; đánh giá sau khám |
| **Trợ lý AI** | Gợi ý khoa từ triệu chứng, trả lời về BHYT, giá, quy trình kèm nguồn; tìm giờ trống và giữ chỗ; nhận dấu hiệu cấp cứu và hướng dẫn gọi 115 |
| **Lễ tân** | Tiếp nhận trong ngày, check-in bằng mã, hàng đợi, đặt hộ và hủy hộ tại quầy, tra cứu bệnh nhân |
| **Bác sĩ** | Danh sách khám hôm nay, lịch tuần, gọi vào, ghi chú, hoàn thành |
| **Quản trị** | Thống kê, tài khoản nhân viên, bác sĩ và lịch làm việc, ngày lễ, bảng giá, nhật ký thao tác, duyệt đánh giá, kho tri thức, nhật ký AI, cài đặt |

Có giao diện sáng và tối, dùng được trên điện thoại.

| Đặt lịch | Trợ lý AI giữ chỗ |
|---|---|
| ![Đặt lịch](docs/images/dat-lich.webp) | ![Trợ lý AI](docs/images/tro-ly-ai.webp) |
| **Trợ lý nhận dấu hiệu cấp cứu** | **Lễ tân** |
| ![Cấp cứu](docs/images/tro-ly-cap-cuu.webp) | ![Lễ tân](docs/images/le-tan.webp) |

![Trang quản trị, giao diện tối](docs/images/quan-tri-toi.webp)

## Công nghệ

- **Web:** Next.js 16, React 19, TypeScript, Tailwind CSS, TanStack Query.
- **API:** Python 3.13, FastAPI, SQLAlchemy, Alembic. Chat trả lời dần qua SSE.
- **Dữ liệu:** PostgreSQL 16 chạy trong Docker.
- **AI:** chế độ cơ bản bằng luật và tìm kiếm BM25; dùng Claude khi có khóa API.
- **Kiểm thử:** pytest, Playwright, axe.

## Điểm kỹ thuật chính

- **Không đặt trùng:** khóa chính `(doctor_id, starts_at)` trong PostgreSQL quyết định ai được giờ, không dựa vào kiểm tra trong code.
- **AI không tự đặt lịch:** trợ lý chỉ giữ chỗ, người dùng phải bấm Xác nhận. Hội thoại có dấu hiệu cấp cứu bị khóa đặt lịch và nhả giờ đang giữ.
- **Dữ liệu cá nhân:** số điện thoại, CCCD, thẻ BHYT, email được che trước khi lưu hội thoại hay gửi cho mô hình.
- **Kiểu dữ liệu một nguồn:** kiểu TypeScript sinh từ OpenAPI của API.

## Cài đặt và chạy

Cần Windows, Docker Desktop đang mở, Python 3.13, Node.js 24, khoảng 1,5 GB RAM trống và ba cổng 3100, 8010, 15432.

```powershell
git clone https://github.com/hieu2204/datn.git
cd datn
npm --prefix apps/web ci
npm --prefix apps/web run build
.\scripts\start.ps1
```

`start.ps1` tự tạo `.env`, bật cơ sở dữ liệu, nạp dữ liệu mẫu, rồi chạy API, worker và web. Mở <http://localhost:3100>. Những lần sau chỉ cần chạy lại `start.ps1`.

Dừng tất cả, giữ dữ liệu:

```powershell
.\scripts\stop.ps1
```

### Tài khoản demo

Email và mật khẩu của bệnh nhân, lễ tân, bác sĩ, admin nằm trong [accounts.json](an-tam-data/seed/accounts.json). Hai trang đăng nhập tách riêng:

- Bệnh nhân: <http://localhost:3100/dang-nhap>
- Lễ tân, bác sĩ, admin: <http://localhost:3100/nhan-vien/dang-nhap>

Tài khoản demo đăng nhập bằng mật khẩu. Địa chỉ của chúng là giả nên không nhận được thư.

**Chỉ chạy bản này trên máy cá nhân:** mật khẩu demo là công khai.

### Gửi email thật (bắt buộc để đăng ký, đăng nhập bằng mã, quên mật khẩu)

Mã xác thực chỉ đến được người dùng khi bật gửi thư. Ví dụ với Gmail:

1. Bật **Xác minh 2 bước**, rồi tạo **mật khẩu ứng dụng** tại <https://myaccount.google.com/apppasswords>.
2. Sửa `.env`:

   ```
   MAIL_MODE=smtp
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_SECURITY=starttls
   SMTP_USER=<Gmail của bạn>
   SMTP_PASSWORD=<mật khẩu ứng dụng, viết liền>
   SMTP_FROM=<Gmail của bạn>
   ```

3. Chạy `.\scripts\stop.ps1` và `.\scripts\start.ps1`.
4. Trong trang quản trị, **Cài đặt hệ thống → Email**, đổi **Email trả lời** thành địa chỉ có thật.

Gửi từ Gmail cá nhân, thư có thể vào mục Thư rác; người nhận đánh dấu "Không phải thư rác" hoặc tạo bộ lọc.

Test trình duyệt **xóa và nạp lại dữ liệu demo** của hệ thống đang chạy, nên đừng chạy khi còn dữ liệu cần giữ. Test đọc mã trực tiếp từ API nên phải chạy hệ thống với `MAIL_MODE=outbox`:

```powershell
$env:MAIL_MODE='outbox'; .\scripts\start.ps1
```

### Tạo quản trị viên đầu tiên trên máy chủ thật

`APP_ENV=production` không chạy với tài khoản mẫu. Tạo quản trị viên bằng lệnh sau, rồi thêm nhân viên khác trong trang **Tài khoản**:

```powershell
cd apps/api; .venv/Scripts/python -m app.create_admin admin@benhvien.vn "Họ và tên"
```

Lệnh in mật khẩu tạm một lần; người dùng phải đổi khi đăng nhập.

### Bật đăng nhập Google (không bắt buộc)

Chưa điền mã thì nút Google không hiện. Để bật:

1. Vào [Google Cloud Console](https://console.cloud.google.com/), tạo một project.
2. Mở **Google Auth Platform**, khai báo tên ứng dụng, chọn đối tượng **External**. Khi ứng dụng còn ở chế độ thử nghiệm, thêm các Gmail sẽ dùng vào **Test users**.
3. Vào **Clients**, tạo client loại **Web application** với **Authorized redirect URI**:
   `http://localhost:3100/api/v1/auth/google/callback`
4. Chép Client ID và Client secret vào `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` trong `.env`, rồi chạy `.\scripts\stop.ps1` và `.\scripts\start.ps1`.

Chỉ nhận địa chỉ Gmail hoặc Google Workspace, và chỉ dành cho bệnh nhân. Người vào lần đầu phải đồng ý điều khoản trước khi có tài khoản; email đã có tài khoản thì được gắn với Google.

### Tìm theo ngữ nghĩa (không bắt buộc)

Trợ lý tìm tài liệu theo từ khóa; có thêm mô hình embedding chạy tại máy thì hiểu được cách hỏi khác chữ trong tài liệu. Tải một lần (khoảng 135 MB, `multilingual-e5-small`) rồi tính vector:

```powershell
cd apps/api; .venv/Scripts/python -m app.ai.fetch_model; .venv/Scripts/python -m app.ai.embed_index
```

So sánh ba cách tìm trên 66 câu (`apps/api/evals/retrieval.jsonl`, đo ngày 30/12/2026):

| Cách tìm | Đúng tài liệu đầu (câu dùng từ gần) | Đúng tài liệu đầu (câu diễn đạt khác) | Trong 3 tài liệu đầu (diễn đạt khác) |
|---|---|---|---|
| Từ khóa | 93% | 56% | 81% |
| Vector | 89% | 59% | 93% |
| Kết hợp | 96% | 70% | 89% |

Chạy lại: `cd apps/api; .venv/Scripts/python evals/run_retrieval.py`. Bộ câu do người làm dự án soạn và ngưỡng 0,88 được chọn trên chính bộ này, nên số liệu có phần lạc quan.

### Bật Claude (không bắt buộc)

Điền `ANTHROPIC_API_KEY` vào `.env` rồi khởi động lại. Nội dung chat của người đã đồng ý sẽ được gửi tới Anthropic. Đặt hạn mức chi phí trong trang quản trị.

### Sao lưu và phục hồi

```powershell
.\scripts\backup.ps1
```

`restore.ps1` phục hồi vào một CSDL khác rồi so số dòng; xem hướng dẫn ở đầu tệp.

### Đưa lên máy chủ (không bắt buộc)

Cách đóng gói bằng Docker, HTTPS và những việc phải tự chuẩn bị nằm ở [deploy/README.md](deploy/README.md). Cấu hình này mới kiểm cú pháp, chưa chạy thử trên máy chủ.

## Kịch bản demo

Đặt lại dữ liệu trước mỗi lần. **Mọi lịch đặt thử sẽ mất.** Đồng hồ của ứng dụng trở về 07:40 của ngày bác sĩ Lê Minh có ca.

```powershell
cd apps/api; .venv/Scripts/python -m app.seed demo-reset
```

1. Khách hỏi trợ lý "Khám BHYT cần mang gì?": có câu trả lời kèm nguồn.
2. Nhắn "Đau ngực dữ dội, vã mồ hôi": hiện hướng dẫn gọi 115, khóa đặt lịch.
3. Bệnh nhân An đăng nhập, mở cuộc trò chuyện mới, nhắn "Đau ngực khi leo cầu thang", trả lời câu hỏi an toàn rồi đặt bác sĩ Lê Minh lúc 09:00.
4. Bệnh nhân Bình chọn cùng 09:00: được báo hết chỗ và gợi ý giờ khác.
5. Lễ tân check-in bằng mã lịch rồi gọi vào.
6. Bác sĩ Minh ghi chú và hoàn thành.
7. An gửi đánh giá, admin duyệt, đánh giá hiện ở hồ sơ bác sĩ.
8. Admin đổi thời gian giữ chỗ: lần giữ kế tiếp đếm theo giá trị mới.

## Kiểm thử

```powershell
.\scripts\check.ps1
```

Lệnh trên chạy lint, kiểm tra kiểu, đối chiếu hợp đồng API và test backend. Thử trên trình duyệt khi hệ thống đang chạy (cần Chrome, có đặt lại dữ liệu demo):

```powershell
npm --prefix apps/web run e2e
```

Kết quả ngày 26/12/2026 trên máy phát triển (8 GB RAM); hai dòng đo tải lấy từ ngày 25/12:

| Kiểm tra | Kết quả |
|---|---|
| Test backend | 890/890 đạt |
| Thử trên trình duyệt | 48/48 đạt |
| 100 tài khoản đặt cùng một giờ, 20 vòng | mỗi vòng đúng 1 người được |
| 50 người dùng, nghỉ 2–5 giây mỗi trang | p95 109 ms, không lỗi |
| 50 người bấm cùng lúc mỗi giây | p95 1080 ms, không lỗi |

## Hướng phát triển

- Chỉ định cận lâm sàng kèm tệp kết quả xét nghiệm, đơn thuốc điện tử liên thông.
- Hóa đơn điện tử, hoàn tiền, tính mức hưởng BHYT, webhook payOS (hiện server tự hỏi trạng thái).

### Thu phí bằng QR payOS

Bác sĩ ghi dịch vụ đã làm, lễ tân lập phiếu ở mục Thu phí, người bệnh trả bằng tiền mặt hoặc QR. Điền `PAYOS_CLIENT_ID`, `PAYOS_API_KEY`, `PAYOS_CHECKSUM_KEY` vào `.env` rồi khởi động lại; để trống thì chỉ thu tiền mặt. payOS không có môi trường thử nên đặt `PAYOS_TEST_AMOUNT=2000` khi thử.

## Giới hạn

- Ở chế độ cơ bản, câu diễn đạt khác tài liệu phần lớn vẫn chưa được trả lời (19% trên bộ đo), vì ngưỡng gần nghĩa đặt cao để không trích nhầm.
- Luật nhận dấu hiệu cấp cứu **chưa được người có chuyên môn y duyệt** và vẫn có thể bỏ sót. Các bài cẩm nang và nội dung BHYT đã dẫn nguồn nhưng chưa được người có chuyên môn duyệt.
- Nhánh Claude mới gọi API thật vài lượt thử (claude-haiku-5-5), chưa đo trên bộ câu đánh giá.
- Gửi email qua SMTP mới thử với Gmail, chưa thử tên miền riêng. Chưa có hóa đơn điện tử. Quét QR bằng camera chưa thử với máy ảnh thật.
- Chưa thử trên Firefox, Safari và trình đọc màn hình.

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `apps/api` | API, worker nhắc lịch, trợ lý AI, test và bộ câu đánh giá |
| `apps/web` | Giao diện web và bài thử trình duyệt |
| `an-tam-data` | Dữ liệu mẫu và kho tri thức của trợ lý |
| `docs` | [Hợp đồng kỹ thuật](docs/HOP-DONG-KY-THUAT.md): API, bảng dữ liệu, mã lỗi; [báo cáo đồ án](docs/Bao-cao-do-an-An-Tam.docx); [nguồn của luật cấp cứu](docs/nguon-luat-cap-cuu.md) |
| `scripts` | Bật, tắt, kiểm tra |
