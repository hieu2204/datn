"""Chạy lần lượt các lệnh nặng trên máy ít RAM.

Dùng:  python scripts/heavy.py -- <lệnh> [tham số...]

Mỗi lúc chỉ một lệnh được chạy. Khóa là khóa file của hệ điều hành nên tự nhả
khi tiến trình giữ khóa chết, không để lại khóa mồ côi.
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

LOCK_PATH = Path(__file__).resolve().parent.parent / ".heavy.lock"
INFO_PATH = LOCK_PATH.with_suffix(".info")
POLL_SECONDS = 1.0
REPORT_EVERY = 15.0
# Lệnh con gọi lại heavy.py (vd. check.ps1) thì không khóa lần nữa, tránh tự chờ mình.
NESTED_ENV = "ANTAM_HEAVY_HELD"

if os.name == "nt":
    import ctypes
    import msvcrt
    from ctypes import wintypes

    def try_lock(fd: int) -> bool:
        os.lseek(fd, 0, os.SEEK_SET)
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False

    def tie_children_to_me() -> None:
        """heavy.py bị ép dừng thì Windows dừng luôn lệnh con, không để nó chạy lén."""

        class BasicLimits(ctypes.Structure):
            _fields_ = [
                ("PerProcessUserTimeLimit", wintypes.LARGE_INTEGER),
                ("PerJobUserTimeLimit", wintypes.LARGE_INTEGER),
                ("LimitFlags", wintypes.DWORD),
                ("MinimumWorkingSetSize", ctypes.c_size_t),
                ("MaximumWorkingSetSize", ctypes.c_size_t),
                ("ActiveProcessLimit", wintypes.DWORD),
                ("Affinity", ctypes.c_size_t),
                ("PriorityClass", wintypes.DWORD),
                ("SchedulingClass", wintypes.DWORD),
            ]

        class ExtendedLimits(ctypes.Structure):
            _fields_ = [
                ("BasicLimitInformation", BasicLimits),
                ("IoInfo", ctypes.c_ulonglong * 6),
                ("ProcessMemoryLimit", ctypes.c_size_t),
                ("JobMemoryLimit", ctypes.c_size_t),
                ("PeakProcessMemoryUsed", ctypes.c_size_t),
                ("PeakJobMemoryUsed", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
        ]
        kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        limits = ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags = 0x2000  # KILL_ON_JOB_CLOSE
        job = kernel32.CreateJobObjectW(None, None)
        # Handle của job được giữ mở tới khi tiến trình này kết thúc.
        if not (
            job
            and kernel32.SetInformationJobObject(
                job, 9, ctypes.byref(limits), ctypes.sizeof(limits)
            )
            and kernel32.AssignProcessToJobObject(job, kernel32.GetCurrentProcess())
        ):
            say("không gắn được lệnh con vào job, bỏ qua")
else:
    import fcntl

    def tie_children_to_me() -> None:
        pass

    def try_lock(fd: int) -> bool:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except OSError:
            return False


def say(message: str) -> None:
    print(f"[heavy] {message}", file=sys.stderr, flush=True)


def holder() -> str:
    try:
        return INFO_PATH.read_text(encoding="utf-8").strip() or "không rõ"
    except OSError:
        return "không rõ"


def acquire() -> int:
    # O_NOINHERIT là mặc định của os.open: tiến trình con không giữ hộ khóa.
    fd = os.open(LOCK_PATH, os.O_RDWR | os.O_CREAT)
    started = time.monotonic()
    last_report = None
    while not try_lock(fd):
        now = time.monotonic()
        if last_report is None or now - last_report >= REPORT_EVERY:
            say(f"đang chờ {int(now - started)}s, đang chạy: {holder()}")
            last_report = now
        time.sleep(POLL_SECONDS)
    return fd


def run(command: list[str]) -> int:
    # npm, npx trên Windows là file .cmd nên phải tìm đường dẫn đầy đủ.
    executable = shutil.which(command[0])
    if executable is None:
        say(f"không tìm thấy lệnh: {command[0]}")
        return 127
    process = subprocess.Popen(
        [executable, *command[1:]], env={**os.environ, NESTED_ENV: "1"}
    )
    while True:
        try:
            return process.wait()
        except KeyboardInterrupt:
            # Ctrl+C đã tới cả tiến trình con; chờ nó dọn dẹp rồi mới nhả khóa.
            continue


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if args[:1] == ["--"]:
        args = args[1:]
    if not args:
        say("dùng: python scripts/heavy.py -- <lệnh> [tham số...]")
        return 2
    if os.environ.get(NESTED_ENV):
        return run(args)
    acquire()
    tie_children_to_me()
    INFO_PATH.write_text(f"PID {os.getpid()}: {' '.join(args)}", encoding="utf-8")
    try:
        return run(args)
    finally:
        INFO_PATH.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
