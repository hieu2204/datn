"""Tạo .env từ .env.example với mật khẩu ngẫu nhiên. Đã có .env thì giữ nguyên."""

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    target = ROOT / ".env"
    if target.exists():
        print(".env đã có, giữ nguyên")
        return
    db_password = secrets.token_hex(24)
    content = (ROOT / ".env.example").read_text(encoding="utf-8")
    content = (
        content.replace("APP_SECRET=CHANGE_ME", f"APP_SECRET={secrets.token_hex(32)}")
        .replace("POSTGRES_PASSWORD=CHANGE_ME", f"POSTGRES_PASSWORD={db_password}")
        .replace("antam:CHANGE_ME@", f"antam:{db_password}@")
    )
    # Chế độ "x": không bao giờ ghi đè .env vừa được người khác tạo.
    with target.open("x", encoding="utf-8", newline="\n") as file:
        file.write(content)
    print("Đã tạo .env với mật khẩu ngẫu nhiên")


if __name__ == "__main__":
    main()
