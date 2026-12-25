"""Đổi ngày tương đối trong appointments.json ra ngày thật.

Chỉ dùng thư viện chuẩn: an-tam-data/tools/validate_seed.py cũng nhập tệp này bằng Python hệ thống.
"""

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

SEED_DIR = Path(__file__).resolve().parents[4] / "an-tam-data" / "seed"
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
SEARCH_DAYS = 60

HISTORY_DAYS = 14
HISTORY_REASONS = {
    "le-minh": "Tái khám tăng huyết áp",
    "hoang-yen": "Hồi hộp, tim đập nhanh",
    "nguyen-oanh": "Khám sức khỏe định kỳ",
    "pham-quang": "Đau bụng, ợ chua",
    "do-loan": "Ho kéo dài",
    "le-quyen": "Mỏi mắt, nhìn mờ",
}
HISTORY_CHANNELS = ("web", "ai_chat", "counter", "web", "ai_chat")


def read(name: str) -> Any:
    return json.loads((SEED_DIR / f"{name}.json").read_text(encoding="utf-8"))


def session_of(value: str) -> str:
    return "morning" if value < "12:00" else "afternoon"


@dataclass(frozen=True)
class Planned:
    """Một lịch hẹn mẫu đã có ngày thật. `code` mang ngày khám lúc tạo, như lịch thật."""

    patient_id: str
    doctor_id: str
    starts_at: datetime
    status: str
    channel: str
    no: int
    created_at: datetime
    reason: str
    moved_from: datetime | None = None
    doctor_note: str | None = None
    cancel_reason: str | None = None

    @property
    def first_date(self) -> date:
        return (self.moved_from or self.starts_at).date()

    @property
    def code(self) -> str:
        return f"BK-{self.first_date:%Y%m%d}-{self.no:04d}"


@dataclass(frozen=True)
class Plan:
    now: datetime
    appointments: list[Planned]
    leaves: list[dict[str, Any]]
    counters: dict[date, int]


@dataclass
class Calendar:
    """Bác sĩ có ca buổi nào vào thứ nào, trừ ngày lễ."""

    shifts: dict[str, set[tuple[int, str]]]
    holidays: set[date] = field(default_factory=set)

    @classmethod
    def from_seed(cls) -> "Calendar":
        return cls(
            shifts={
                doctor["id"]: {(shift["weekday"], shift["session"]) for shift in doctor["shifts"]}
                for doctor in read("doctors")
            },
            holidays={date.fromisoformat(item["date"]) for item in read("holidays")},
        )

    def works(self, doctor_id: str, day: date, session: str) -> bool:
        shift = (day.isoweekday(), session)
        return day not in self.holidays and shift in self.shifts[doctor_id]

    def find(self, doctor_id: str, start: date, session: str, step: int = 1) -> date:
        """Ngày có ca gần `start` nhất, tính cả `start`; `step=-1` thì lùi."""
        for distance in range(SEARCH_DAYS):
            day = start + timedelta(days=distance * step)
            if self.works(doctor_id, day, session):
                return day
        raise ValueError(f"{doctor_id} không có ca {session} trong {SEARCH_DAYS} ngày từ {start}")


def _at(day: date, clock_time: str) -> datetime:
    return datetime.combine(day, time.fromisoformat(clock_time), VN_TZ)


def _created_at(starts_at: datetime, now: datetime, item: dict[str, Any]) -> datetime:
    # Lệch thêm vài phút theo số thứ tự để giờ đặt không trùng khít giờ khám.
    return min(starts_at, now) - timedelta(days=item["booked"], minutes=11 + item["no"] % 50)


def build(today: date, calendar: Calendar | None = None) -> Plan:
    """Kế hoạch nạp dữ liệu nếu chạy demo-reset vào ngày `today` (giờ Việt Nam)."""
    calendar = calendar or Calendar.from_seed()
    seed = read("appointments")
    demo = seed["demo"]
    demo_day = calendar.find(demo["doctor_id"], today, demo["session"])
    now = _at(demo_day, demo["time"])

    def resolve(doctor_id: str, offset: int, session: str) -> date:
        start = demo_day + timedelta(days=offset)
        if offset == 0:
            if not calendar.works(doctor_id, start, session):
                raise ValueError(f"{doctor_id} không có ca {session} ngày demo {start}")
            return start
        return calendar.find(doctor_id, start, session, 1 if offset > 0 else -1)

    def slot(doctor_id: str, item: dict[str, Any]) -> datetime:
        day = resolve(doctor_id, item["day"], session_of(item["time"]))
        return _at(day, item["time"])

    planned = []
    for item in seed["appointments"]:
        starts_at = slot(item["doctor_id"], item)
        moved_from = item.get("moved_from")
        planned.append(
            Planned(
                patient_id=item["patient_id"],
                doctor_id=item["doctor_id"],
                starts_at=starts_at,
                status=item["status"],
                channel=item["channel"],
                no=item["no"],
                created_at=_created_at(starts_at, now, item),
                reason=item["reason"],
                moved_from=slot(item["doctor_id"], moved_from) if moved_from else None,
                doctor_note=item.get("doctor_note"),
                cancel_reason=item.get("cancel_reason"),
            )
        )
    planned += _history(calendar, demo_day, planned)

    counters: dict[date, int] = {demo_day: demo["last_no"]}
    for item in planned:
        counters[item.first_date] = max(counters.get(item.first_date, 0), item.no)
    leaves = [
        {
            "doctor_id": leave["doctor_id"],
            "date": _leave_day(calendar, leave, demo_day),
            "session": leave["session"],
            "reason": leave["reason"],
        }
        for leave in seed["leaves"]
    ]
    return Plan(now, planned, leaves, counters)


def _leave_day(calendar: Calendar, leave: dict[str, Any], demo_day: date) -> date:
    start = demo_day + timedelta(days=leave["day"])
    sessions = ("morning", "afternoon") if leave["session"] == "full" else (leave["session"],)
    return min(
        calendar.find(leave["doctor_id"], start, session)
        for session in sessions
        if any(part == session for _, part in calendar.shifts[leave["doctor_id"]])
    )


def _history(calendar: Calendar, demo_day: date, fixed: list[Planned]) -> Iterator[Planned]:
    """Lịch đã qua của 14 ngày trước, để lịch tuần và trang tổng quan có số liệu.

    Người khám là khách vãng lai trong patients.json; mọi giá trị suy từ số đếm, không ngẫu nhiên.
    """
    walk_ins = [item["id"] for item in read("patients") if item["account_id"] is None]
    busy = {(item.doctor_id, item.starts_at) for item in fixed}
    counter = 0
    for back in range(HISTORY_DAYS, 0, -1):
        day = demo_day - timedelta(days=back)
        no = 40
        for position, (doctor_id, reason) in enumerate(HISTORY_REASONS.items()):
            for session, first in (("morning", "07:30"), ("afternoon", "13:30")):
                if not calendar.works(doctor_id, day, session):
                    continue
                # Mỗi bác sĩ lệch nhau một ô nên cùng ngày không ai trùng người khám cùng giờ.
                starts_at = _at(day, first) + timedelta(minutes=15 * position)
                counter += 1
                no += 1
                if (doctor_id, starts_at) in busy:
                    continue
                yield Planned(
                    patient_id=walk_ins[counter % len(walk_ins)],
                    doctor_id=doctor_id,
                    starts_at=starts_at,
                    status="no_show" if counter % 11 == 0 else "completed",
                    channel=HISTORY_CHANNELS[counter % len(HISTORY_CHANNELS)],
                    no=no,
                    created_at=starts_at - timedelta(days=1 + counter % 4, minutes=17),
                    reason=reason,
                )
