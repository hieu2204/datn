# Đưa An Tâm lên máy chủ

> **Trạng thái:** cấu hình đã qua kiểm cú pháp bằng `docker compose config`. **Chưa build image, chưa chạy thử lần nào.** Hãy thử trọn các bước trên một máy chủ nháp trước.

> **Chưa được cho bệnh nhân thật dùng** khi luật nhận dấu hiệu cấp cứu chưa có người chuyên môn y duyệt. Bác sĩ và bệnh viện trong danh mục là dữ liệu minh họa.

Không đưa bản `APP_ENV=dev` lên mạng: ở chế độ `MAIL_MODE=outbox`, API `/dev/mailbox` trả cả mã xác thực.

## Chủ dự án phải tự làm

1. Thuê máy chủ Linux, nên từ 2 GB RAM (ước lượng, chưa đo), cài Docker Engine và Docker Compose.
2. Mua tên miền, tạo bản ghi A trỏ về máy chủ. Mở cổng 80 và 443, SSH chỉ dùng khóa.
3. Mở tài khoản gửi email, xác minh tên miền (SPF, DKIM), lấy thông tin SMTP.
4. Nếu dùng đăng nhập Google: khai thêm địa chỉ trả về `https://<tên miền>/api/v1/auth/google/callback`.
5. Tự điền khóa và mật khẩu trên máy chủ. Không gửi qua chat, không đưa vào git.
6. Tìm hiểu quy định về dữ liệu cá nhân và dữ liệu sức khỏe trước khi thu thông tin người thật.

## Cài lần đầu

```bash
git clone <địa chỉ kho mã> antam && cd antam/deploy
cp .env.production.example .env.production
chmod 600 .env.production
openssl rand -hex 32   # chạy hai lần, cho POSTGRES_PASSWORD và APP_SECRET
nano .env.production

alias antam='docker compose --env-file .env.production -f docker-compose.prod.yml'
antam config -q                                # thiếu giá trị thì báo ngay
antam build                                    # cần nhiều RAM, xem dưới
antam up -d --wait db
antam run --rm api alembic upgrade head
antam run --rm api python -m app.seed catalog  # khoa, bác sĩ, giá, ngày lễ, tri thức; không có tài khoản
antam run --rm api python -m app.create_admin ban@example.com "Họ và tên"
antam up -d
```

- `POSTGRES_PASSWORD` chỉ dùng chữ và số vì nó nằm trong địa chỉ kết nối.
- Mật khẩu tạm của quản trị viên hiện một lần và hết hạn sau 72 giờ. Lỡ hạn thì chạy lại `create_admin` với email khác, rồi cấp lại cho tài khoản cũ trong trang **Tài khoản**.
- Đăng nhập tại `https://<tên miền>/nhan-vien/dang-nhap`. Vào **Cài đặt** đổi địa chỉ trả lời thư, mặc định `hotro@antam.example` không có thật.
- Máy chủ ít RAM thì build ở máy khác, rồi chuyển image:
  `docker save antam-api antam-web | ssh <máy chủ> docker load`.
- Đổi tên miền thì phải build lại web.

## Kiểm tra sau khi chạy

```bash
curl -i https://<tên miền>/api/v1/health
antam ps
antam logs --tail 100 api worker
```

| `/health` trả | Nghĩa là |
|---|---|
| 200, `status: ok` | Bình thường |
| 200, `status: degraded`, `worker: false` | Tiến trình nền ngừng: thư và nhắc hẹn không chạy. Xem `antam logs worker` |
| 503 | Không nối được CSDL |

Dùng một dịch vụ giám sát gọi địa chỉ này mỗi phút, báo khi mã khác 200 hoặc thân không có `"status":"ok"`.

Sau đó tự đăng ký một tài khoản để chắc mã xác thực tới hộp thư thật.

## Sao lưu

Script trong `scripts/` dành cho Windows. Trên máy chủ, chạy trong thư mục `deploy`:

```bash
mkdir -p ../backups && chmod 700 ../backups
antam exec -T db pg_dump -U antam -d antam -Fc > ../backups/antam-$(date +%Y%m%d-%H%M%S).dump
```

Ảnh bác sĩ tải lên nằm ngoài CSDL, sao lưu riêng:

```bash
antam exec -T api tar -C /srv/antam/uploads -czf - . > ../backups/anh-$(date +%Y%m%d-%H%M%S).tar.gz
```

Đặt lịch hằng ngày bằng cron, mã hóa và chép ra máy khác: tệp có dữ liệu cá nhân và **không** tự mã hóa. Bản sao lưu chưa phục hồi thử thì chưa tính là có. Thử trên máy cá nhân:

```powershell
.\scripts\restore.ps1 -File backups\antam-....dump -Database antam_test_restore
```

## Tìm theo ngữ nghĩa

Image `antam-api` đã tải sẵn mô hình embedding lúc build. Sau khi nâng cấp từ bản cũ, tính vector cho tài liệu đang có:

```bash
antam run --rm api python -m app.ai.embed_index
```

## Cập nhật

Sao lưu trước, rồi:

```bash
git pull
antam build
antam stop api worker
antam run --rm api alembic upgrade head
antam up -d
```

## Giới hạn đã biết

- Giới hạn theo địa chỉ IP chỉ áp cho đăng nhập, gửi mã và chat của khách (làm trong API, `IP_OTP_LIMIT`, `IP_CHAT_LIMIT`). Các đường khác chưa giới hạn. Đặt CDN hay proxy khác trước Caddy thì phải khai `trusted_proxies`, nếu không mọi người chung một IP.
- Mạng `outside` dùng dải cố định `172.30.57.0/24`. Trùng dải có sẵn trên máy chủ thì đổi cả `subnet`, `ip_range`, địa chỉ của Caddy và `FORWARDED_ALLOW_IPS`.
- Tài khoản quản trị chưa có xác thực hai bước.
- Ứng dụng dùng chung một tài khoản CSDL có toàn quyền.
- Thư gửi theo kiểu "ít nhất một lần": worker bị tắt đúng lúc đang gửi thì người nhận có thể nhận hai thư giống nhau.
- `api` chỉ được chạy một tiến trình.
