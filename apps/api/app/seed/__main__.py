"""python -m app.seed load | demo-reset (hợp đồng mục 12)."""

import sys

from app.core import clock
from app.core.config import settings
from app.core.db import SessionLocal, engine
from app.seed import demo, loader

DEMO_DATABASE = "antam"


class Refused(Exception):
    """Lệnh không được phép chạy ở môi trường này."""


def load() -> None:
    if settings.app_env == "production":
        raise Refused("Không nạp tài khoản mẫu ở production")
    with SessionLocal.begin() as db:
        counts = loader.load(db)
    print("Đã nạp " + ", ".join(f"{count} {name}" for name, count in counts.items()))


def demo_reset() -> None:
    if settings.app_env != "dev" or engine.url.database != DEMO_DATABASE:
        raise Refused(f"demo-reset chỉ chạy khi APP_ENV=dev và CSDL tên {DEMO_DATABASE}")
    with SessionLocal.begin() as db:
        plan = demo.reset(db)
        now = clock.now(db)
    print(f"Đã đặt lại dữ liệu demo, {len(plan.appointments)} lịch hẹn.")
    print(f"Đồng hồ demo: {clock.to_vn(now):%H:%M %d/%m/%Y}. Mật khẩu: xem accounts.json")


COMMANDS = {"load": load, "demo-reset": demo_reset}


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print("Dùng: python -m app.seed load | demo-reset", file=sys.stderr)
        return 2
    try:
        COMMANDS[sys.argv[1]]()
    except Refused as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
