"""Cấu hình đọc từ .env ở gốc dự án; biến môi trường được ưu tiên hơn tệp."""

from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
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
    mail_mode: Literal["outbox"] = "outbox"
    rate_limit_enabled: bool = True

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
        return self


settings = Settings()
