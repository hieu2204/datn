# Dùng cho cả api và worker. Dựng từ thư mục gốc của kho mã, xem docker-compose.prod.yml.
FROM python:3.13.14-slim-trixie

ENV PYTHONUTF8=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

# Mã tính đường dẫn từ gốc kho (app/core/config.py: ROOT_DIR), nên giữ nguyên cấu trúc thư mục.
WORKDIR /srv/antam/apps/api
COPY apps/api/requirements.txt ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt
COPY apps/api/alembic.ini ./
COPY apps/api/alembic ./alembic
COPY apps/api/app ./app
COPY an-tam-data /srv/antam/an-tam-data
# Mô hình tìm theo ngữ nghĩa (khoảng 135 MB), khóa phiên bản và kiểm mã băm. Hai biến giả chỉ để
# đọc được cấu hình lúc build.
RUN DATABASE_URL=postgresql://build APP_SECRET=build python -m app.ai.fetch_model

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin antam
# Volume ảnh tải lên nhận quyền sở hữu từ thư mục này.
RUN install -d -o antam /srv/antam/uploads
USER 10001

EXPOSE 8010
# Đúng một tiến trình: khóa theo hội thoại nằm trong bộ nhớ. Không ghi log truy cập vì query có thể
# chứa triệu chứng. Keep-alive 75 giây để Next không gửi vào kết nối uvicorn vừa đóng.
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8010", \
     "--no-access-log", "--timeout-keep-alive", "75"]
