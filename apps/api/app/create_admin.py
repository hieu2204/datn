"""Tạo quản trị viên đầu tiên cho máy chủ mới, nơi không được nạp tài khoản mẫu.

Dùng:  python -m app.create_admin <email> "<họ tên>"
"""

import sys

from pydantic import ValidationError

from app.core.db import SessionLocal, engine
from app.core.errors import AppError
from app.schemas.admin_accounts import StaffAccountCreate
from app.services.accounts import create_staff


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
    print(f"Đã tạo quản trị viên {email}")
    print(f"Mật khẩu tạm (chỉ hiện một lần, phải đổi khi đăng nhập): {password}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
