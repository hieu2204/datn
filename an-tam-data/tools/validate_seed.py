"""Kiểm dữ liệu mẫu trước khi nạp. Chạy từ gốc dự án, chỉ cần Python:

    python an-tam-data/tools/validate_seed.py

In từng lỗi và trả mã 1 nếu có lỗi.
"""

import re
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.seed.timeline import Calendar, build, read, session_of  # noqa: E402

SESSIONS = {"morning", "afternoon"}
GENDERS = {"male", "female", "other"}
RELATIONS = {"self", "father", "mother", "child", "spouse", "other"}
CHANNELS = {"web", "ai_chat", "counter"}
CRITERIA = {"chuyen_mon", "thai_do", "giai_thich", "thoi_gian_cho"}
TITLE_OF_SERVICE = {
    "KB-BS": "BS", "KB-CKI": "BS.CKI", "KB-THS": "ThS.BS",
    "KB-CKII": "BS.CKII", "KB-TS": "TS.BS", "KB-PGS": "PGS.TS.BS",
}
BHYT_EXPECTED = {"KB-TQ": "no", "MAT-THILUC": "depends", "RHM-NHORK": "depends"}
ACCOUNTS = {
    "acc-an": "patient", "acc-binh": "patient", "acc-khoa": "patient", "acc-du": "patient",
    "acc-letan": "receptionist", "acc-bs-minh": "doctor", "acc-bs-lan": "doctor", "acc-admin": "admin",
}
# Đủ mọi thứ trong tuần, Tết Dương lịch và ranh giới 30 ngày.
FIRST_DAY, DAYS_TO_TRY = date(2026, 12, 14), 120

errors: list[str] = []


def check(ok: object, message: str) -> None:
    if not ok:
        errors.append(message)


def unique(items: list, key: str, name: str) -> None:
    for value, count in Counter(item[key] for item in items).items():
        check(count == 1, f"{name}: {key} {value} lặp {count} lần")


departments, doctors, services = read("departments"), read("doctors"), read("services")
reviews, patients, holidays = read("reviews"), read("patients"), read("holidays")
accounts = read("accounts")
policies = read("hospital")["policies"]
calendar = Calendar.from_seed()
doctor_by_id = {doctor["id"]: doctor for doctor in doctors}
department_ids = {item["id"] for item in departments}

for items, key, name in (
    (departments, "id", "departments"), (doctors, "id", "doctors"), (services, "code", "services"),
    (reviews, "id", "reviews"), (patients, "id", "patients"), (holidays, "date", "holidays"),
    (accounts["accounts"], "id", "accounts"), (accounts["accounts"], "email", "accounts"),
):
    unique(items, key, name)

# --- Khoa, bác sĩ, giá -------------------------------------------------------
for item in departments:
    count = sum(doctor["department_id"] == item["id"] for doctor in doctors)
    check(count == item["doctor_count"] and count > 0, f"khoa {item['id']}: sai số bác sĩ")
    check("co giật" not in item["symptoms"], f"khoa {item['id']}: 'co giật' là dấu hiệu cấp cứu")

for doctor in doctors:
    who = f"bác sĩ {doctor['id']}"
    check(doctor["department_id"] in department_ids, f"{who}: khoa không tồn tại")
    check(doctor["gender"] in GENDERS, f"{who}: giới tính {doctor['gender']}")
    check(doctor["fee"] > 0 and doctor["position"], f"{who}: thiếu phí hoặc chức danh")
    check(doctor["shifts"], f"{who}: không có ca")
    for shift in doctor["shifts"]:
        day, session = shift["weekday"], shift["session"]
        check(session in SESSIONS and 1 <= day <= 6, f"{who}: ca lạ {shift}")
        check(day != 6 or session == "morning", f"{who}: thứ Bảy chỉ làm buổi sáng")
    stars = {int(star): count for star, count in doctor["rating_distribution"].items()}
    total = sum(stars.values())
    check(set(stars) == {1, 2, 3, 4, 5} and min(stars.values()) >= 0, f"{who}: phân bố sao sai")
    check(total == doctor["review_count"], f"{who}: tổng phân bố sao khác số đánh giá")
    average = sum(star * count for star, count in stars.items()) / total
    check(abs(average - doctor["rating"]) < 0.05, f"{who}: điểm {doctor['rating']} khác {average:.2f}")
    if doctor["photo_url"]:
        photo = ROOT / "apps" / "web" / "public" / doctor["photo_url"].lstrip("/")
        check(photo.is_file(), f"{who}: thiếu ảnh {photo.name}")

for item in services:
    code = item["code"]
    check(item["price"] > 0, f"dịch vụ {code}: giá không hợp lệ")
    check(item["bhyt"] in {"yes", "no", "depends"}, f"dịch vụ {code}: bhyt {item['bhyt']}")
    check(item["bhyt"] == BHYT_EXPECTED.get(code, item["bhyt"]), f"dịch vụ {code}: sai mức BHYT")
    check(item["price_from"] == (item["group"] == "Khám bệnh"), f"dịch vụ {code}: sai price_from")
    fees = [doctor["fee"] for doctor in doctors if doctor["title"] == TITLE_OF_SERVICE.get(code)]
    check(not fees or min(fees) == item["price"], f"dịch vụ {code}: 'từ' phải bằng phí thấp nhất")

# --- Đánh giá ----------------------------------------------------------------
for item in reviews:
    who = f"đánh giá {item['id']}"
    if item["doctor_id"] not in doctor_by_id:
        errors.append(f"{who}: bác sĩ không tồn tại")
        continue
    day = date.fromisoformat(item["visit_date"])
    check(
        any(calendar.works(item["doctor_id"], day, session) for session in SESSIONS),
        f"{who}: {day} bác sĩ không có ca",
    )
    scores = [item["rating"], *item["criteria"].values()]
    check(set(item["criteria"]) == CRITERIA and all(1 <= n <= 5 for n in scores), f"{who}: sai điểm")
    check(item["status"] in {"approved", "pending", "hidden"}, f"{who}: trạng thái {item['status']}")
    check(item["comment"] and item["author_label"], f"{who}: thiếu nội dung")

# --- Tài khoản, người khám ---------------------------------------------------
roles = {item["id"]: item["role"] for item in accounts["accounts"]}
check(roles == ACCOUNTS, "accounts.json: danh sách tài khoản khác hợp đồng mục 12")
password = accounts["password"]
check(
    len(password) >= 8 and re.search("[A-Za-z]", password) and re.search("[0-9]", password),
    "accounts.json: mật khẩu mẫu không đạt luật mật khẩu",
)
for item in accounts["accounts"]:
    check(item["email"] == item["email"].lower(), f"{item['id']}: email phải chữ thường")
    check((item["role"] == "doctor") == (item["doctor_id"] in doctor_by_id), f"{item['id']}: doctor_id")

per_account = Counter(item["account_id"] for item in patients if item["account_id"])
own_profiles = Counter(
    item["account_id"] for item in patients if item["account_id"] and item["relation"] == "self"
)
for account_id, count in per_account.items():
    check(roles.get(account_id) == "patient", f"{account_id}: không phải tài khoản bệnh nhân")
    check(count <= policies["max_patient_profiles"], f"{account_id}: quá số hồ sơ")
    check(own_profiles[account_id] == 1, f"{account_id}: phải có đúng một hồ sơ bản thân")
for item in patients:
    who = f"người khám {item['id']}"
    check(item["gender"] in GENDERS and item["relation"] in RELATIONS, f"{who}: giới tính, quan hệ")
    check(date(1900, 1, 1) < date.fromisoformat(item["dob"]) < FIRST_DAY, f"{who}: ngày sinh")
    masked, phone = item["bhyt_masked"], item["phone"]
    check(not masked or re.fullmatch(r"[A-Z]{2}\d{2}x{9}\d{2}", masked), f"{who}: thẻ BHYT chưa che")
    check(not phone or re.fullmatch(r"0\d{9}", phone), f"{who}: số điện thoại")
patient_by_id = {item["id"]: item for item in patients}

# --- Lịch hẹn: thử chạy demo-reset vào từng ngày ------------------------------
for step in range(DAYS_TO_TRY):
    today = FIRST_DAY + timedelta(days=step)
    try:
        plan = build(today, calendar)
    except (ValueError, KeyError) as error:
        errors.append(f"demo-reset ngày {today}: {error!r}")
        continue
    demo_day = plan.now.date()
    where = f"demo-reset ngày {today}"
    check(demo_day >= today and calendar.works("le-minh", demo_day, "morning"), f"{where}: ngày demo")
    active = [item for item in plan.appointments if item.status != "cancelled"]
    for label, values in (
        ("mã lịch", [item.code for item in plan.appointments]),
        ("bác sĩ và giờ", [(item.doctor_id, item.starts_at) for item in active]),
        ("người khám và giờ", [(item.patient_id, item.starts_at) for item in active]),
    ):
        repeated = [value for value, count in Counter(values).items() if count > 1]
        check(not repeated, f"{where}: trùng {label} {repeated[:3]}")
    leaves = {(leave["doctor_id"], leave["date"]) for leave in plan.leaves}
    upcoming: Counter[str] = Counter()
    no_shows: Counter[str] = Counter()
    for item in plan.appointments:
        who = f"{where}, {item.code}"
        start, now = item.starts_at, plan.now
        account_id = patient_by_id[item.patient_id]["account_id"]
        check(
            calendar.works(item.doctor_id, start.date(), session_of(f"{start:%H:%M}")),
            f"{who}: {start} ngoài ca",
        )
        check(start.minute % 15 == 0, f"{who}: lệch lưới 15 phút")
        check(item.channel in CHANNELS, f"{who}: kênh {item.channel}")
        check((item.doctor_id, start.date()) not in leaves, f"{who}: rơi vào ngày nghỉ")
        check(item.created_at < min(start, now), f"{who}: tạo sau giờ khám hoặc sau hiện tại")
        check(start.date() <= demo_day + timedelta(days=30), f"{who}: quá 30 ngày")
        check(item.no <= plan.counters[item.first_date], f"{who}: số lớn hơn bộ đếm")
        if item.status == "confirmed":
            check(start > now, f"{who}: đã xác nhận nhưng đã qua giờ")
            upcoming[account_id] += 1
        elif item.status == "completed":
            check(start < now, f"{who}: đã khám nhưng chưa tới giờ")
        elif item.status == "no_show":
            check(start + timedelta(minutes=30) < now, f"{who}: chưa đủ 30 phút để tính vắng")
            if now - start < timedelta(days=90):
                no_shows[account_id] += 1
    check(upcoming["acc-an"] == 1, f"{where}: An phải có 1 lịch sắp tới")
    check(upcoming["acc-du"] == 3, f"{where}: Du phải có 3 lịch sắp tới")
    check(upcoming["acc-binh"] == 0, f"{where}: Bình không có lịch sắp tới")
    check(no_shows["acc-khoa"] == 3, f"{where}: Khoa phải có 3 lần vắng")
    minh = [item for item in active if item.doctor_id == "le-minh" and item.starts_at.date() == demo_day]
    times = {f"{item.starts_at:%H:%M}" for item in minh}
    check(7 <= len(minh) <= 8 and "09:00" not in times, f"{where}: lịch Lê Minh sai")
    states = Counter(item.status for item in minh)
    check(states["completed"] == 2 and states["checked_in"] == 1, f"{where}: trạng thái lịch Lê Minh")
    check(plan.counters[demo_day] == 41, f"{where}: bộ đếm ngày demo phải là 41")
    khang = next(item for item in plan.appointments if item.patient_id == "p-khang")
    check(khang.starts_at.date() >= demo_day + timedelta(days=7), f"{where}: lịch của Khang quá gần")
    done = next(item for item in plan.appointments if item.patient_id == "p-hoa")
    check(plan.now - done.starts_at < timedelta(days=30), f"{where}: lượt khám của Hoa quá 30 ngày")
    check(all(day >= demo_day + timedelta(days=7) for _, day in leaves), f"{where}: ngày nghỉ quá gần")

print(
    f"{len(departments)} khoa, {len(doctors)} bác sĩ, {len(services)} dịch vụ, {len(reviews)} đánh giá, "
    f"{len(accounts['accounts'])} tài khoản, {len(patients)} người khám; thử {DAYS_TO_TRY} ngày demo."
)
for message in errors[:50]:
    print("LỖI", message)
print(f"{len(errors)} lỗi")
sys.exit(1 if errors else 0)
