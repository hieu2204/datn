# ruff: noqa: T201 (tập lệnh chạy tay, in kết quả ra màn hình)
"""Tải 50 người dùng cùng lúc trên hệ thống đang chạy, chỉ đọc. Chạy tay, pytest không gom tệp này.

python -m tests.g7.load50 [http://127.0.0.1:8010] [giây] [burst]
Mặc định mỗi người nghỉ 2-5 giây giữa hai trang. `burst`: cả 50 người bấm cùng nhịp mỗi giây.
"""

import datetime as dt
import random
import statistics
import sys
import threading
import time
from collections import Counter, defaultdict

import httpx

PATHS = [
    "/doctors",
    "/doctors/le-minh",
    "/doctors/le-minh/slots?from={day}&to={end}",
    "/departments",
    "/services",
    "/doctors?q=minh",
]


def main() -> int:
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8010"
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 40
    burst = "burst" in sys.argv
    today = dt.datetime.fromisoformat(
        httpx.get(f"{base}/api/v1/health").json()["server_now"]
    ).date()
    window = {"day": today, "end": today + dt.timedelta(days=6)}
    paths = [path.format(**window) for path in PATHS]
    times: dict[str, list[float]] = defaultdict(list)
    codes: Counter[int] = Counter()
    deadline = time.monotonic() + seconds

    def user(number: int) -> None:
        with httpx.Client(base_url=f"{base}/api/v1", timeout=30) as client:
            step = number
            time.sleep(0 if burst else random.uniform(0, 4))
            while time.monotonic() < deadline:
                path = paths[step % len(paths)]
                started = time.perf_counter()
                codes[client.get(path).status_code] += 1
                times[path].append(time.perf_counter() - started)
                step += 1
                time.sleep(1 if burst else random.uniform(2, 5))

    threads = [threading.Thread(target=user, args=(number,)) for number in range(50)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    everything = [value for values in times.values() for value in values]
    p95 = statistics.quantiles(everything, n=20)[-1] * 1000
    for path, values in sorted(times.items()):
        print(
            f"{path:62} {len(values):5} p95 {statistics.quantiles(values, n=20)[-1] * 1000:.0f} ms"
        )
    print(f"tổng {len(everything)}, p95 {p95:.0f} ms, chậm nhất {max(everything) * 1000:.0f} ms")
    print(f"mã trả về {dict(codes)}")
    return int(p95 >= 500 or any(code != 200 for code in codes))


if __name__ == "__main__":
    sys.exit(main())
