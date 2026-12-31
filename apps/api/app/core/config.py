"""Cấu hình đọc từ .env ở gốc dự án; biến môi trường được ưu tiên hơn tệp."""

from email.utils import parseaddr
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[4]
PLACEHOLDER = "CHANGE_ME"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_env: Literal["dev", "test", "production"] = "dev"
    database_url: SecretStr
    app_secret: SecretStr
    web_origin: str = "http://localhost:3100"
    cookie_secure: bool = False
    anthropic_api_key: SecretStr = SecretStr("")
    ai_model: str = "claude-opus-5-6"
    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")
    mail_mode: Literal["outbox", "smtp"] = "outbox"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_from: str = ""
    smtp_security: Literal["starttls", "ssl", "none"] = "starttls"
    rate_limit_enabled: bool = True
    # Trần mỗi giờ theo địa chỉ IP, đặt rộng vì cả một cơ quan hay quán cà phê có thể chung một IP.
    ip_otp_limit: int = 60
    ip_chat_limit: int = 100
    # Để trống cả ba = chỉ thu tiền mặt.
    payos_client_id: str = ""
    payos_api_key: SecretStr = SecretStr("")
    payos_checksum_key: SecretStr = SecretStr("")
    # Khác 0: QR chỉ thu đúng số này, để thử bằng tiền thật mà không mất cả phí khám.
    payos_test_amount: int = 0
    # Ảnh quản trị viên tải lên; trên máy chủ là một volume riêng.
    upload_dir: Path = ROOT_DIR / "uploads"
    embed_model_dir: Path = ROOT_DIR / "models" / "e5-small"

    @field_validator("payos_test_amount", mode="before")
    @classmethod
    def empty_means_off(cls, value: object) -> object:
        return value or 0

    @property
    def payos_enabled(self) -> bool:
        return bool(
            self.payos_client_id
            and self.payos_api_key.get_secret_value()
            and self.payos_checksum_key.get_secret_value()
        )

    @model_validator(mode="after")
    def reject_incomplete_smtp(self) -> "Settings":
        if self.mail_mode != "smtp":
            return self
        if not self.smtp_host:
            raise ValueError("MAIL_MODE=smtp cần SMTP_HOST")
        address = parseaddr(self.smtp_from)[1]
        if address != self.smtp_from or "@" not in address:
            raise ValueError("MAIL_MODE=smtp cần SMTP_FROM là một địa chỉ email, không kèm tên")
        if self.smtp_security == "none" and self.smtp_user:
            raise ValueError("SMTP_SECURITY=none sẽ gửi mật khẩu không mã hóa, hãy bỏ SMTP_USER")
        return self

    @model_validator(mode="after")
    def reject_weak_production(self) -> "Settings":
        if self.app_env != "production":
            return self
        for name in ("database_url", "app_secret"):
            if PLACEHOLDER in getattr(self, name).get_secret_value():
                raise ValueError(f"production không được dùng {name.upper()} mặc định")
        if len(self.app_secret.get_secret_value()) < 32:
            raise ValueError("production cần APP_SECRET dài ít nhất 32 ký tự")
        if not self.cookie_secure:
            raise ValueError("production cần COOKIE_SECURE=true")
        if not self.rate_limit_enabled:
            raise ValueError("production không được tắt RATE_LIMIT_ENABLED")
        if self.payos_test_amount:
            raise ValueError("production không được đặt PAYOS_TEST_AMOUNT")
        return self


settings = Settings()
