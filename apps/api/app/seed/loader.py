"""Nạp danh mục, tài khoản mẫu và kho tri thức. Chạy lại được, không đụng giao dịch.

Chạy lại chỉ thêm dòng còn thiếu và cập nhật phần mô tả của danh mục. Những gì admin hoặc người
dùng đổi được (phí, ca, điểm đánh giá, mật khẩu...) giữ nguyên; muốn về ban đầu thì demo-reset.
"""

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ai import kb
from app.core import clock
from app.core.security import hash_password
from app.core.text import fold
from app.enums import AccountStatus, ConsentPurpose, ReviewStatus
from app.models import (
    Account,
    Base,
    Consent,
    Department,
    Doctor,
    DoctorShift,
    Holiday,
    Patient,
    Review,
    Service,
)
from app.seed.timeline import read
from app.services.auth import CONSENT_VERSION


def _put(
    db: Session, model: type[Base], rows: list[dict[str, Any]], *, refresh: tuple[str, ...] = ()
) -> None:
    """Thêm dòng mới; dòng đã có thì chỉ ghi lại các cột trong `refresh`."""
    statement = insert(model).values(rows)
    keys = list(model.__table__.primary_key.columns)
    if refresh:
        statement = statement.on_conflict_do_update(
            index_elements=keys, set_={name: statement.excluded[name] for name in refresh}
        )
    else:
        statement = statement.on_conflict_do_nothing(index_elements=keys)
    db.execute(statement)


def _departments(db: Session) -> dict[str, str]:
    rows = [
        {
            "id": item["id"],
            "name": item["name"],
            "short_name": item["short_name"],
            "group_name": item["group"],
            "location": item["location"],
            "description": item["description"],
            "symptoms": item["symptoms"],
            "sort_order": position,
            "search_text": fold(
                " ".join(("khoa", item["name"], item["description"], *item["symptoms"]))
            ),
        }
        for position, item in enumerate(read("departments"), start=1)
    ]
    _put(db, Department, rows, refresh=tuple(name for name in rows[0] if name != "id"))
    return {row["id"]: row["name"] for row in rows}


def _doctors(db: Session, department_names: dict[str, str], *, ratings: bool) -> int:
    existing = set(db.scalars(select(Doctor.id)))
    doctors = read("doctors")
    rows = []
    for item in doctors:
        distribution = item["rating_distribution"]
        rating = Decimal(str(item["rating"]))
        if not ratings:
            distribution, rating = dict.fromkeys(distribution, 0), Decimal(0)
        words = (
            "bác sĩ",
            item["display_name"],
            item["position"],
            "khoa",
            department_names[item["department_id"]],
            *item["focus"],
        )
        rows.append(
            {
                name: item[name]
                for name in (
                    "id", "name", "title", "display_name", "gender", "department_id",
                    "years_experience", "position", "focus", "fee", "accepts_bhyt", "photo_url",
                    "bio", "career", "education", "room",
                )
            }
            | {
                "rating": rating,
                "review_count": item["review_count"] if ratings else 0,
                "rating_distribution": distribution,
                "rating_sum": sum(int(star) * count for star, count in distribution.items()),
                "active": True,
                "search_text": fold(" ".join(words)),
            }
        )  # fmt: skip
    _put(
        db,
        Doctor,
        rows,
        refresh=(
            "name", "title", "display_name", "gender", "department_id", "years_experience",
            "position", "focus", "photo_url", "career", "education", "room", "search_text",
        ),
    )  # fmt: skip
    shifts = [
        {"id": f"{item['id']}-{shift['weekday']}-{shift['session']}", "doctor_id": item["id"]}
        | shift
        for item in doctors
        if item["id"] not in existing
        for shift in item["shifts"]
    ]
    if shifts:
        _put(db, DoctorShift, shifts)
    return len(rows)


def _services(db: Session) -> int:
    # Sau lần nạp đầu, bảng giá thuộc về quản trị viên: nạp lại không ghi đè, không thêm lại.
    if existing := db.scalar(select(func.count()).select_from(Service)):
        return existing
    rows = [
        {
            "code": item["code"],
            "group_name": item["group"],
            "name": item["name"],
            "price": item["price"],
            "price_from": item["price_from"],
            "note": item["note"],
            "bhyt": item["bhyt"],
            "sort_order": position,
        }
        for position, item in enumerate(read("services"), start=1)
    ]
    _put(db, Service, rows)
    return len(rows)


def _holidays(db: Session) -> None:
    _put(
        db,
        Holiday,
        [{"date": date.fromisoformat(item["date"]), "name": item["name"]} for item in
         read("holidays")],
    )  # fmt: skip


def _accounts(db: Session, now: datetime) -> int:
    seed = read("accounts")
    password_hash = hash_password(seed["password"])
    accounts = [
        item
        | {
            "password_hash": password_hash,
            "status": AccountStatus.active,
            "email_verified_at": now,
            "consent_at": now if item["role"] == "patient" else None,
            "consent_version": CONSENT_VERSION if item["role"] == "patient" else None,
            "is_demo": True,
            "created_at": now,
        }
        for item in seed["accounts"]
    ]
    _put(db, Account, accounts)
    _put(
        db,
        Patient,
        [
            item | {"dob": date.fromisoformat(item["dob"]), "created_at": now}
            for item in read("patients")
        ],
    )
    _put(
        db,
        Consent,
        [
            {
                "id": f"{item['id']}-{purpose}",
                "account_id": item["id"],
                "purpose": purpose,
                "granted": True,
                "version": CONSENT_VERSION,
                "created_at": now,
            }
            for item in seed["accounts"]
            if item["role"] == "patient"
            for purpose in (ConsentPurpose.terms, ConsentPurpose.health_data)
        ],
    )
    return len(accounts)


def _reviews(db: Session) -> int:
    rows = [
        {
            "id": item["id"],
            "doctor_id": item["doctor_id"],
            "rating": item["rating"],
            "criteria": item["criteria"],
            "comment": item["comment"],
            "author_label": item["author_label"],
            "visit_date": date.fromisoformat(item["visit_date"]),
            "status": ReviewStatus(item["status"]),
            "created_at": datetime.combine(
                date.fromisoformat(item["visit_date"]), time(19), clock.VN_TZ
            ),
        }
        for item in read("reviews")
    ]
    _put(db, Review, rows)
    return len(rows)


def load_catalog(db: Session, *, ratings: bool = False) -> dict[str, int]:
    """Phần dùng được ở máy chủ thật: không tài khoản, không người bệnh, không đánh giá mẫu.

    `ratings`: ghi cả điểm đánh giá mẫu của bác sĩ, chỉ khi nạp cùng các đánh giá mẫu.
    """
    department_names = _departments(db)
    counts = {
        "khoa": len(department_names),
        "bác sĩ": _doctors(db, department_names, ratings=ratings),
        "dịch vụ": _services(db),
    }
    _holidays(db)
    counts["tài liệu"] = kb.load_all(db)
    return counts


def load(db: Session) -> dict[str, int]:
    """Nạp mọi thứ trong giao dịch hiện tại, trả số dòng của từng loại."""
    counts = load_catalog(db, ratings=True)
    counts["tài khoản"] = _accounts(db, clock.now(db))
    counts["đánh giá"] = _reviews(db)
    return counts
