"""Tạo quản trị viên đầu tiên cho máy chủ mới, nơi không được nạp tài khoản mẫu.

Dùng:  python -m app.create_admin <email> "<họ tên>"

Để quá 72 giờ không đăng nhập thì mật khẩu tạm hết hạn: chạy lại lệnh với một email khác, rồi dùng
tài khoản đó cấp lại mật khẩu cho tài khoản cũ trong trang Tài khoản.
"""

import sys

from pydantic import ValidationError

from app.core.db import SessionLocal, engine
from app.core.errors import AppError
from app.schemas.admin_accounts import StaffAccountCreate
from app.services.accounts import TEMPORARY_PASSWORD_TTL, create_staff


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        body = StaffAccountCreate(email=sys.argv[1], full_name=sys.argv[2], role="admin")
        with SessionLocal.begin() as db:
            account, password = create_staff(db, None, body)
            email = account.email
    except ValidationError:
        print("Email hoặc họ tên không hợp lệ", file=sys.stderr)
        return 1
    except AppError as error:
        print("; ".join(error.details.get("fields", {}).values()) or error.message, file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    hours = int(TEMPORARY_PASSWORD_TTL.total_seconds() // 3600)
    print(f"Đã tạo quản trị viên {email}")
    print(f"Hiện một lần, hết hạn sau {hours} giờ, phải đổi khi đăng nhập.")
    print(f"Mật khẩu tạm: {password}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
