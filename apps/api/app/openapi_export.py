"""Ghi apps/api/openapi.json để web sinh kiểu: python -m app.openapi_export"""

import json
import sys
from pathlib import Path

from app.main import create_app

TARGET = Path(__file__).resolve().parents[1] / "openapi.json"


def render() -> str:
    # Luôn xuất cả /dev vì trang hộp thư giả của web cần kiểu.
    return json.dumps(create_app("dev").openapi(), ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    """`--check`: không ghi, chỉ báo tệp hiện có đã cũ hay chưa."""
    content = render()
    if "--check" in sys.argv[1:]:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != content:
            print("openapi.json đã cũ, chạy: python -m app.openapi_export", file=sys.stderr)
            return 1
        return 0
    TARGET.write_text(content, encoding="utf-8", newline="\n")
    print(f"Đã ghi {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
