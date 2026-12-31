"""Sinh bộ dữ liệu mẫu (seed) cho đồ án Bệnh viện An Tâm.

Chạy:  python tools/generate_seed.py
Kết quả ghi vào thư mục seed/ (JSON, UTF-8). Kết quả luôn giống nhau mỗi lần chạy (random seed cố định).

Ngày của lịch hẹn, ngày nghỉ mẫu là tương đối so với ngày demo; `python -m app.seed demo-reset`
đổi ra ngày thật. Tệp `accounts.json` và `holidays.json` viết tay, script này không đụng tới.
Sửa xong chạy `python an-tam-data/tools/validate_seed.py`.

Nguyên tắc dữ liệu:
- Bệnh viện, bác sĩ, bệnh nhân, đánh giá, lịch hẹn: MÔ PHỎNG (không phải người thật).
- Giá dịch vụ: MINH HỌA theo mặt bằng bệnh viện tư, không phải bảng giá của cơ sở thật nào.
- Quy định BHYT, quy trình khám: xem thư mục knowledge/ (dựa trên văn bản thật, có ghi nguồn).
"""
import json
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(2026)
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "seed"
OUT.mkdir(exist_ok=True)
TODAY = date(2026, 12, 14)  # mốc sinh ngày đánh giá, cố định để kết quả luôn giống nhau

HOSPITAL = {
    "name": "Bệnh viện An Tâm",
    "type": "Bệnh viện đa khoa (giả định cho đồ án)",
    "address": "Số 1 Đường Minh Họa, Quận Mẫu, TP. Đô Án",
    "hotline": "1900 0000",
    "emergency": "115 hoặc 113",
    "email": "hotro@antam.example",
    "hours": {
        "weekday": "Thứ Hai – Thứ Sáu: 7:00 – 17:00 (nghỉ trưa 11:30 – 13:00)",
        "saturday": "Thứ Bảy: 7:00 – 11:30",
        "sunday": "Chủ nhật: nghỉ khám ngoại trú",
        "emergency": "Cấp cứu: 24/7",
    },
    "slot_minutes": 15,
    "note": "Dữ liệu minh họa cho đồ án tốt nghiệp. Không phải cơ sở y tế có thật.",
}

POLICIES = {
    "hold_minutes": 10,
    "book_ahead_days": 30,
    "max_reschedules": 2,
    "change_cancel_min_hours": 4,
    "no_show_after_minutes": 30,
    "no_show_lock": {"count": 3, "window_days": 90, "lock_days": 30},
    "max_upcoming_per_account": 3,
    "max_patient_profiles": 5,
    "review_requires_completed_visit": True,
    "review_window_days": 30,
    "payment": "Thanh toán sau khi khám, bằng tiền mặt hoặc QR. Đặt lịch online không mất phí.",
}

# 15 chuyên khoa. color = cặp biến dept/<id>/bg|fg trong Figma.
DEPARTMENTS = [
    ("noi-tong-quat", "Nội tổng quát", "Nội", "Tầng 1, nhà A",
     "Khám sức khỏe tổng quát, bệnh nội khoa thường gặp; nơi tiếp nhận khi chưa rõ nên khám khoa nào.",
     ["mệt mỏi kéo dài", "sốt không rõ nguyên nhân", "sụt cân", "khám sức khỏe định kỳ", "chưa biết khám khoa nào"]),
    ("tim-mach", "Tim mạch", "Nội", "Tầng 3, nhà B",
     "Tăng huyết áp, bệnh mạch vành, rối loạn nhịp tim, suy tim.",
     ["đau ngực", "hồi hộp", "tim đập nhanh", "khó thở khi gắng sức", "huyết áp cao", "phù chân"]),
    ("tieu-hoa", "Tiêu hóa", "Nội", "Tầng 2, nhà A",
     "Bệnh dạ dày, đại tràng, gan mật; nội soi tiêu hóa.",
     ["đau bụng", "ợ chua", "trào ngược", "rối loạn tiêu hóa", "đi ngoài ra máu", "vàng da"]),
    ("ho-hap", "Hô hấp", "Nội", "Tầng 2, nhà B",
     "Hen phế quản, COPD, viêm phổi, ho kéo dài.",
     ["ho kéo dài", "khò khè", "khó thở", "đau tức ngực khi thở", "ho ra đờm"]),
    ("than-kinh", "Thần kinh", "Nội", "Tầng 4, nhà B",
     "Đau đầu, chóng mặt, mất ngủ, động kinh, di chứng đột quỵ.",
     ["đau đầu", "chóng mặt", "tê bì tay chân", "mất ngủ", "run tay", "tiền sử co giật"]),
    ("noi-tiet", "Nội tiết – Đái tháo đường", "Nội", "Tầng 3, nhà A",
     "Đái tháo đường, bệnh tuyến giáp, rối loạn mỡ máu.",
     ["khát nhiều", "tiểu nhiều", "đường huyết cao", "bướu cổ", "tăng cân nhanh", "mỡ máu cao"]),
    ("than-tiet-nieu", "Thận – Tiết niệu", "Nội", "Tầng 3, nhà A",
     "Sỏi thận, nhiễm trùng tiết niệu, bệnh thận mạn, tiền liệt tuyến.",
     ["tiểu buốt", "tiểu rắt", "đau hông lưng", "tiểu ra máu", "phù mặt"]),
    ("co-xuong-khop", "Cơ xương khớp", "Nội", "Tầng 1, nhà B",
     "Đau lưng, thoái hóa khớp, gút, viêm khớp dạng thấp, loãng xương.",
     ["đau khớp", "đau lưng", "cứng khớp buổi sáng", "sưng ngón chân", "đau vai gáy"]),
    ("tai-mui-hong", "Tai Mũi Họng", "Chuyên khoa lẻ", "Tầng 2, nhà C",
     "Viêm xoang, viêm họng, viêm tai, nội soi tai mũi họng.",
     ["đau họng", "nghẹt mũi", "chảy mũi", "ù tai", "đau tai", "khàn tiếng"]),
    ("mat", "Mắt", "Chuyên khoa lẻ", "Tầng 2, nhà C",
     "Tật khúc xạ, khô mắt, đục thủy tinh thể, đo thị lực.",
     ["mờ mắt", "đỏ mắt", "khô mắt", "nhìn đôi", "cận thị"]),
    ("rang-ham-mat", "Răng Hàm Mặt", "Chuyên khoa lẻ", "Tầng 1, nhà C",
     "Khám răng, cạo vôi, trám răng, nhổ răng khôn.",
     ["đau răng", "chảy máu chân răng", "ê buốt răng", "sưng lợi", "răng khôn"]),
    ("da-lieu", "Da liễu", "Chuyên khoa lẻ", "Tầng 1, nhà C",
     "Mụn, viêm da, dị ứng, nấm da, bệnh móng tóc.",
     ["nổi mẩn ngứa", "mụn", "phát ban", "rụng tóc", "nấm da"]),
    ("nhi", "Nhi", "Đối tượng đặc biệt", "Tầng 1, nhà D",
     "Khám bệnh trẻ em dưới 16 tuổi, tư vấn dinh dưỡng và tiêm chủng.",
     ["trẻ sốt", "trẻ ho", "trẻ biếng ăn", "trẻ tiêu chảy", "trẻ phát ban"]),
    ("san-phu-khoa", "Sản phụ khoa", "Đối tượng đặc biệt", "Tầng 2, nhà D",
     "Khám thai, phụ khoa, kế hoạch hóa gia đình.",
     ["khám thai", "trễ kinh", "đau bụng kinh", "khí hư bất thường", "tư vấn tránh thai"]),
    ("yhct-phcn", "Y học cổ truyền – Phục hồi chức năng", "Khác", "Tầng 4, nhà A",
     "Châm cứu, xoa bóp bấm huyệt, vật lý trị liệu sau chấn thương, đột quỵ.",
     ["đau mỏi vai gáy", "phục hồi sau đột quỵ", "phục hồi sau chấn thương", "đau thần kinh tọa"]),
]

# Học hàm, học vị → phí khám (VNĐ, minh họa) và số năm kinh nghiệm tối thiểu
TITLES = {
    "BS": (150_000, 3), "BS.CKI": (200_000, 6), "ThS.BS": (300_000, 7),
    "BS.CKII": (350_000, 12), "TS.BS": (400_000, 12), "PGS.TS.BS": (500_000, 20),
}

# Bác sĩ đã xuất hiện trong Figma: giữ nguyên để thiết kế khớp dữ liệu
FIXED_DOCTORS = [
    ("le-minh", "Lê Minh", "ThS.BS", "nam", "tim-mach", 12, "Phó trưởng khoa Tim mạch",
     ["Tăng huyết áp", "Bệnh mạch vành", "Siêu âm tim"]),
    ("hoang-yen", "Hoàng Yến", "TS.BS", "nữ", "tim-mach", 18, "Trưởng khoa Tim mạch",
     ["Rối loạn nhịp tim", "Holter điện tim", "Suy tim"]),
    ("do-tuan", "Đỗ Tuấn", "ThS.BS", "nam", "tim-mach", 9, None,
     ["Tim mạch can thiệp", "Đau thắt ngực"]),
    ("ngo-phuong", "Ngô Phương", "TS.BS", "nữ", "tim-mach", 15, None,
     ["Bệnh van tim", "Tim bẩm sinh người lớn"]),
    ("tran-ha", "Trần Hà", "BS.CKI", "nữ", "tai-mui-hong", 9, None,
     ["Viêm xoang", "Nội soi tai mũi họng"]),
    ("pham-quang", "Phạm Quang", "TS.BS", "nam", "tieu-hoa", 22, "Trưởng khoa Tiêu hóa",
     ["Nội soi dạ dày", "Bệnh gan mật"]),
    ("nguyen-lan", "Nguyễn Lan", "BS", "nữ", "nhi", 6, None,
     ["Bệnh hô hấp trẻ em", "Dinh dưỡng trẻ em"]),
]

SURNAMES = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý", "Đinh", "Trịnh", "Mai", "Tạ"]
SURNAME_W = [30, 12, 10, 8, 5, 5, 4, 3, 3, 3, 3, 3, 2, 2, 2, 2, 2, 1]
MIDDLE_M = ["Văn", "Đức", "Minh", "Quốc", "Thanh", "Hữu", "Công", "Gia"]
MIDDLE_F = ["Thị", "Thu", "Ngọc", "Thanh", "Minh", "Phương", "Bảo", "Khánh"]
GIVEN_M = ["Hùng", "Nam", "Khoa", "Sơn", "Bình", "Tâm", "Long", "Hải", "Phúc", "Trung", "Quân", "Duy", "Thắng", "Vinh", "Khải", "Đạt", "Hiếu", "Nghĩa"]
GIVEN_F = ["Hạnh", "Mai", "Thảo", "Vy", "Trang", "Linh", "Hương", "Ngân", "Châu", "Quyên", "Nhung", "Thư", "Hiền", "Dung", "Oanh", "Giang", "Loan", "Huyền"]
used_given = {"Minh", "Yến", "Tuấn", "Phương", "Hà", "Quang", "Lan"}

FOCUS = {
    "noi-tong-quat": ["Khám sức khỏe tổng quát", "Tăng huyết áp", "Đái tháo đường type 2", "Bệnh lý người cao tuổi"],
    "tieu-hoa": ["Viêm loét dạ dày", "Hội chứng ruột kích thích", "Gan nhiễm mỡ"],
    "ho-hap": ["Hen phế quản", "COPD", "Ho kéo dài"],
    "than-kinh": ["Đau đầu mạn tính", "Rối loạn giấc ngủ", "Di chứng đột quỵ"],
    "noi-tiet": ["Đái tháo đường", "Bệnh tuyến giáp", "Rối loạn mỡ máu"],
    "than-tiet-nieu": ["Sỏi thận", "Nhiễm trùng tiết niệu", "Bệnh thận mạn"],
    "co-xuong-khop": ["Thoái hóa khớp gối", "Bệnh gút", "Loãng xương"],
    "tai-mui-hong": ["Viêm họng mạn", "Viêm tai giữa", "Ù tai"],
    "mat": ["Tật khúc xạ", "Khô mắt", "Đục thủy tinh thể"],
    "rang-ham-mat": ["Nha khoa tổng quát", "Nhổ răng khôn", "Nha chu"],
    "da-lieu": ["Mụn trứng cá", "Viêm da cơ địa", "Nấm da"],
    "nhi": ["Bệnh hô hấp trẻ em", "Tiêu hóa trẻ em", "Tư vấn tiêm chủng"],
    "san-phu-khoa": ["Khám thai", "Phụ khoa", "Kế hoạch hóa gia đình"],
    "yhct-phcn": ["Châm cứu", "Phục hồi sau đột quỵ", "Vật lý trị liệu"],
    "tim-mach": ["Tăng huyết áp", "Rối loạn nhịp tim"],
}
DOCTORS_PER_DEPT = {"tim-mach": 4, "noi-tong-quat": 3, "nhi": 3, "tieu-hoa": 3, "san-phu-khoa": 3, "co-xuong-khop": 3}
UNIVERSITIES = ["Đại học Y (giả định)", "Đại học Y Dược (giả định)", "Học viện Quân y (giả định)"]
DAYS = ["T2", "T3", "T4", "T5", "T6", "T7"]


def slug(s):
    import unicodedata
    s = s.replace("Đ", "D").replace("đ", "d")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return "-".join(s.lower().split())


def career(years, dept_name, position):
    start = 2026 - years
    mid = start + max(2, years // 2)
    items = [{"from": start, "to": mid, "title": f"Bác sĩ khoa {dept_name}, bệnh viện tuyến tỉnh (giả định)"}]
    items.append({"from": mid, "to": None, "title": (position or f"Bác sĩ khoa {dept_name}") + ", Bệnh viện An Tâm"})
    return items


def education(title, years):
    grad = 2026 - years - 1
    out = [{"year": grad, "degree": "Bác sĩ Đa khoa", "school": random.choice(UNIVERSITIES)}]
    if title in ("BS.CKI", "BS.CKII"):
        out.append({"year": grad + 4, "degree": "Chuyên khoa I", "school": random.choice(UNIVERSITIES)})
    if title == "BS.CKII":
        out.append({"year": grad + 9, "degree": "Chuyên khoa II", "school": random.choice(UNIVERSITIES)})
    if title in ("ThS.BS", "TS.BS", "PGS.TS.BS"):
        out.append({"year": grad + 4, "degree": "Thạc sĩ Y học", "school": random.choice(UNIVERSITIES)})
    if title in ("TS.BS", "PGS.TS.BS"):
        out.append({"year": grad + 9, "degree": "Tiến sĩ Y học", "school": random.choice(UNIVERSITIES)})
    if title == "PGS.TS.BS":
        out.append({"year": grad + 15, "degree": "Phó giáo sư", "school": "Hội đồng Giáo sư Nhà nước (giả định)"})
    return out


def schedule(i):
    """Lịch làm việc mẫu theo tuần: ca sáng 7:00–11:30, ca chiều 13:00–17:00. T7 chỉ sáng."""
    days = random.sample(DAYS[:5], k=random.choice([3, 4, 5]))
    if random.random() < 0.4:
        days.append("T7")
    shifts = {}
    for d in DAYS:
        if d not in days:
            continue
        shifts[d] = ["sang"] if d == "T7" else random.choice([["sang"], ["chieu"], ["sang", "chieu"]])
    return shifts


SHORT_NAMES = {"noi-tiet": "Nội tiết", "yhct-phcn": "Y học cổ truyền"}
departments, doctors = [], []
dept_map = {d[0]: d for d in DEPARTMENTS}
used = set()
for d in FIXED_DOCTORS:
    used.add(d[1])

for did, name, group, loc, desc, symptoms in DEPARTMENTS:
    departments.append({
        "id": did, "name": name, "short_name": SHORT_NAMES.get(did, name), "group": group, "location": loc, "description": desc,
        "symptoms": symptoms, "icon": f"icon/dept/{did}", "color": {"bg": f"dept/{did}/bg", "fg": f"dept/{did}/fg"},
    })

idx = 0
for d in FIXED_DOCTORS:
    did_, name, title, sex, dept, years, pos, focus = d
    fee = {"le-minh": 300_000, "hoang-yen": 400_000, "do-tuan": 350_000, "ngo-phuong": 400_000,
           "tran-ha": 200_000, "pham-quang": 350_000, "nguyen-lan": 200_000}[did_]
    doctors.append({"id": did_, "name": name, "title": title, "display_name": f"{title} {name}", "gender": sex,
                    "department_id": dept, "years_experience": years, "position": pos, "focus": focus,
                    "fee": fee, "accepts_bhyt": True, "photo": f"img/doctor/{did_}", "in_figma": True})

for did, *_ in DEPARTMENTS:
    have = sum(1 for x in doctors if x["department_id"] == did)
    need = DOCTORS_PER_DEPT.get(did, 2) - have
    for k in range(max(0, need)):
        sex = random.choice(["nam", "nữ"])
        for attempt in range(500):
            given = random.choice(GIVEN_M if sex == "nam" else GIVEN_F)
            # ưu tiên tên gọi chưa dùng; sau 60 lần thử thì chỉ cần "họ + tên" không trùng
            if attempt < 60 and given in used_given:
                continue
            full = random.choices(SURNAMES, weights=SURNAME_W)[0] + " " + random.choice(MIDDLE_M if sex == "nam" else MIDDLE_F) + " " + given
            short = full.split()[0] + " " + given
            if short in used:
                continue
            used_given.add(given)
            used.add(short)
            break
        else:
            raise RuntimeError("Không tạo được tên bác sĩ không trùng; mở rộng danh sách tên.")
        title = random.choices(list(TITLES), weights=[3, 4, 4, 2, 2, 0.6])[0]
        if did == "nhi" and k == 0:
            title = "BS.CKII"
        years = TITLES[title][1] + random.randint(0, 10)
        pos = None
        if k == 0 and not any(x["department_id"] == did and x["position"] for x in doctors):
            pos = f"Trưởng khoa {dept_map[did][1]}"
            if title in ("BS", "BS.CKI"):
                title, years = "BS.CKII", max(years, 15)
        doctors.append({"id": slug(short), "name": short, "full_name": full, "title": title, "display_name": f"{title} {short}",
                        "gender": sex, "department_id": did, "years_experience": years, "position": pos,
                        "focus": random.sample(FOCUS[did], k=min(2, len(FOCUS[did]))),
                        "fee": TITLES[title][0], "accepts_bhyt": random.random() < 0.85,
                        "photo": f"img/doctor/{slug(short)}", "in_figma": False})

for i, doc in enumerate(doctors):
    dname = dept_map[doc["department_id"]][1]
    doc["bio"] = (f"{doc['display_name']} có {doc['years_experience']} năm khám và điều trị chuyên ngành {dname.lower()}, "
                  f"chuyên sâu {', '.join(f.lower() for f in doc['focus'])}.")
    doc["career"] = career(doc["years_experience"], dname, doc["position"])
    doc["education"] = education(doc["title"], doc["years_experience"])
    doc["weekly_schedule"] = schedule(i)
    doc["room"] = dept_map[doc["department_id"]][3]

# Giữ đúng lịch đã vẽ trong Figma cho BS Lê Minh: T2, T3, T4 làm; T5 nghỉ
for doc in doctors:
    if doc["id"] == "le-minh":
        doc["weekly_schedule"] = {"T2": ["sang", "chieu"], "T3": ["sang", "chieu"], "T4": ["sang", "chieu"], "T6": ["sang"]}

# ---- Bảng giá (minh họa) ----
SERVICES = [
    # nhóm, mã, tên, giá dịch vụ, ghi chú
    ("Khám bệnh", "KB-BS", "Khám chuyên khoa – Bác sĩ", 150_000, None),
    ("Khám bệnh", "KB-CKI", "Khám chuyên khoa – BS Chuyên khoa I", 200_000, None),
    ("Khám bệnh", "KB-THS", "Khám chuyên khoa – Thạc sĩ, Bác sĩ", 300_000, None),
    ("Khám bệnh", "KB-CKII", "Khám chuyên khoa – BS Chuyên khoa II", 350_000, None),
    ("Khám bệnh", "KB-TS", "Khám chuyên khoa – Tiến sĩ, Bác sĩ", 400_000, None),
    ("Khám bệnh", "KB-PGS", "Khám chuyên khoa – Phó giáo sư", 500_000, None),
    ("Khám bệnh", "KB-TQ", "Gói khám sức khỏe tổng quát cơ bản", 1_200_000, "Gồm khám nội, xét nghiệm máu cơ bản, X-quang ngực, siêu âm ổ bụng"),
    ("Xét nghiệm", "XN-CTM", "Tổng phân tích tế bào máu", 90_000, None),
    ("Xét nghiệm", "XN-GLU", "Đường huyết lúc đói", 40_000, "Nhịn ăn 8 giờ"),
    ("Xét nghiệm", "XN-HBA1C", "HbA1c", 150_000, None),
    ("Xét nghiệm", "XN-LIPID", "Mỡ máu (Cholesterol, Triglyceride, HDL, LDL)", 160_000, "Nhịn ăn 8–12 giờ"),
    ("Xét nghiệm", "XN-GAN", "Chức năng gan (AST, ALT, GGT)", 120_000, None),
    ("Xét nghiệm", "XN-THAN", "Chức năng thận (Ure, Creatinin)", 80_000, None),
    ("Xét nghiệm", "XN-NT", "Tổng phân tích nước tiểu", 60_000, None),
    ("Xét nghiệm", "XN-TSH", "Hormone tuyến giáp (TSH, FT4)", 220_000, None),
    ("Chẩn đoán hình ảnh", "CDHA-SAOB", "Siêu âm ổ bụng tổng quát", 200_000, None),
    ("Chẩn đoán hình ảnh", "CDHA-SATIM", "Siêu âm tim", 350_000, None),
    ("Chẩn đoán hình ảnh", "CDHA-SAGIAP", "Siêu âm tuyến giáp", 180_000, None),
    ("Chẩn đoán hình ảnh", "CDHA-XQN", "X-quang ngực thẳng", 150_000, None),
    ("Thăm dò chức năng", "TD-ECG", "Điện tim (ECG)", 80_000, None),
    ("Thăm dò chức năng", "TD-HOLTER", "Holter điện tim 24 giờ", 900_000, None),
    ("Thăm dò chức năng", "TD-HHAP", "Đo chức năng hô hấp", 250_000, None),
    ("Nội soi", "NS-DD", "Nội soi dạ dày (không gây mê)", 700_000, "Nhịn ăn 6–8 giờ"),
    ("Nội soi", "NS-DDGM", "Nội soi dạ dày có gây mê", 1_800_000, "Cần người nhà đi cùng"),
    ("Nội soi", "NS-TMH", "Nội soi tai mũi họng", 250_000, None),
    ("Mắt", "MAT-THILUC", "Đo thị lực, khúc xạ", 100_000, None),
    ("Răng Hàm Mặt", "RHM-CAOVOI", "Cạo vôi, đánh bóng răng", 300_000, None),
    ("Răng Hàm Mặt", "RHM-TRAM", "Trám răng composite (1 răng)", 400_000, None),
    ("Răng Hàm Mặt", "RHM-NHORK", "Nhổ răng khôn mọc lệch", 2_000_000, "Giá thay đổi theo mức độ"),
    ("YHCT – PHCN", "PHCN-CC", "Châm cứu (1 lần)", 150_000, None),
    ("YHCT – PHCN", "PHCN-VLTL", "Vật lý trị liệu (1 lần)", 200_000, None),
]
# Phí khám theo từng bác sĩ (doctors.json), nên giá nhóm "Khám bệnh" chỉ là mức "từ".
BHYT = {"KB-TQ": "no", "RHM-CAOVOI": "no", "RHM-TRAM": "no", "MAT-THILUC": "depends", "RHM-NHORK": "depends"}
TITLE_OF_SERVICE = {"KB-BS": "BS", "KB-CKI": "BS.CKI", "KB-THS": "ThS.BS", "KB-CKII": "BS.CKII", "KB-TS": "TS.BS", "KB-PGS": "PGS.TS.BS"}


def from_price(code, price):
    """Mức "từ" là phí thấp nhất đang thu của học vị đó, chưa có bác sĩ nào thì giữ giá niêm yết."""
    fees = [d["fee"] for d in doctors if d["title"] == TITLE_OF_SERVICE.get(code)]
    return min(fees, default=price)


services = [{"group": g, "code": c, "name": n, "price": from_price(c, p), "price_from": g == "Khám bệnh", "note": note, "bhyt": BHYT.get(c, "yes")}
            for g, c, n, p, note in SERVICES]

# ---- Người khám mẫu ----
# account = None: khách đến quầy, chỉ để lịch của bác sĩ và hàng đợi có người.
# Số điện thoại và thẻ BHYT là số bịa; CSDL chỉ lưu thẻ ở dạng che.
PATIENTS = [
    # id, tài khoản, họ tên, quan hệ, ngày sinh, giới tính, điện thoại, thẻ BHYT đã che
    ("p-an", "acc-an", "Nguyễn Văn An", "self", "1992-03-12", "male", "0900000123", "DN40xxxxxxxxx21"),
    ("p-hoa", "acc-an", "Trần Thị Hoa", "mother", "1965-08-05", "female", "0910000456", "HT30xxxxxxxxx08"),
    ("p-khang", "acc-an", "Nguyễn Minh Khang", "child", "2020-01-20", "male", None, "TE10xxxxxxxxx35"),
    ("p-binh", "acc-binh", "Trần Quốc Bình", "self", "1988-11-02", "male", "0900000234", None),
    ("p-khoa", "acc-khoa", "Lê Đăng Khoa", "self", "1995-06-17", "male", "0900000345", None),
    ("p-du", "acc-du", "Phạm Thùy Du", "self", "1990-09-25", "female", "0900000456", "DN40xxxxxxxxx67"),
    ("p-du-con", "acc-du", "Phạm Gia Hân", "child", "2019-04-08", "female", None, "TE10xxxxxxxxx52"),
    ("p-q01", None, "Vũ Đình Lâm", "self", "1958-02-14", "male", "0900000501", "HT30xxxxxxxxx11"),
    ("p-q02", None, "Đặng Thị Nga", "self", "1963-07-30", "female", "0900000502", "HT30xxxxxxxxx24"),
    ("p-q03", None, "Bùi Văn Thành", "self", "1971-12-05", "male", "0900000503", "DN40xxxxxxxxx38"),
    ("p-q04", None, "Hoàng Thị Lệ", "self", "1980-05-19", "female", "0900000504", None),
    ("p-q05", None, "Ngô Quang Huy", "self", "1985-10-23", "male", "0900000505", "DN40xxxxxxxxx46"),
    ("p-q06", None, "Dương Thị Bích", "self", "1968-01-09", "female", "0900000506", "HT30xxxxxxxxx59"),
    ("p-q07", None, "Lý Văn Sáng", "self", "1976-08-27", "male", "0900000507", None),
    ("p-q08", None, "Đinh Thu Hà", "self", "1993-03-31", "female", "0900000508", "DN40xxxxxxxxx60"),
    ("p-q09", None, "Trịnh Văn Kiên", "self", "1949-11-11", "male", "0900000509", "HT30xxxxxxxxx73"),
    ("p-q10", None, "Mai Thị Xuân", "self", "1987-06-02", "female", "0900000510", None),
    ("p-q11", None, "Tạ Đức Anh", "self", "1999-09-14", "male", "0900000511", "DN40xxxxxxxxx85"),
    ("p-q12", None, "Hồ Thị Thắm", "self", "1974-04-26", "female", "0900000512", "DN40xxxxxxxxx97"),
]
patients = [dict(zip(("id", "account_id", "full_name", "relation", "dob", "gender", "phone", "bhyt_masked"), row)) for row in PATIENTS]

# ---- Lịch hẹn mẫu, ngày tương đối ----
# day = 0: ngày demo. day > 0: ngày bác sĩ có ca (đúng buổi) gần nhất, cách ngày demo ít nhất chừng đó ngày.
# day < 0: tương tự nhưng lùi về trước. Bỏ qua ngày lễ.
# no: số cuối của mã lịch. booked: đặt trước bao nhiêu ngày. moved_from: ngày giờ trước khi đổi.


def appt(patient, doctor, day, time, status, channel, no, booked, reason, **extra):
    return {"patient_id": patient, "doctor_id": doctor, "day": day, "time": time, "status": status, "channel": channel,
            "no": no, "booked": booked, "reason": reason, **extra}


APPOINTMENTS = [
    # An: 1 sắp tới, 1 đã khám chưa đánh giá, 1 đã hủy
    appt("p-khang", "nguyen-lan", 7, "08:30", "confirmed", "web", 107, 3, "Bé ho, sổ mũi 3 ngày", moved_from={"day": 3, "time": "09:15"}),
    appt("p-hoa", "pham-quang", -10, "10:15", "completed", "web", 31, 4, "Đau thượng vị, ợ chua",
         doctor_note="Theo dõi viêm dạ dày. Hẹn nội soi nếu còn đau sau 2 tuần."),
    appt("p-an", "tran-ha", -20, "14:00", "cancelled", "web", 12, 5, "Viêm họng", cancel_reason="Bận việc đột xuất"),
    # Khoa: 3 lần vắng trong 90 ngày nên đang bị khóa đặt lịch
    appt("p-khoa", "nguyen-oanh", -55, "09:00", "no_show", "web", 18, 3, "Khám sức khỏe định kỳ"),
    appt("p-khoa", "tran-linh", -30, "14:30", "no_show", "web", 26, 2, "Nổi mẩn ngứa"),
    appt("p-khoa", "nguyen-oanh", -5, "10:00", "no_show", "ai_chat", 22, 2, "Mệt mỏi kéo dài"),
    # Du: đủ 3 lịch sắp tới
    appt("p-du", "dang-mai", 2, "08:45", "confirmed", "web", 9, 6, "Khám phụ khoa định kỳ"),
    appt("p-du-con", "pham-chau", 4, "14:15", "confirmed", "ai_chat", 14, 4, "Bé biếng ăn"),
    appt("p-du", "le-quyen", 9, "09:30", "confirmed", "web", 6, 1, "Mỏi mắt, nhìn mờ khi làm việc lâu"),
    # Lê Minh ngày demo, lúc 07:40. Ô 09:00 phải trống cho kịch bản đặt lịch.
    appt("p-q01", "le-minh", 0, "07:00", "completed", "web", 3, 6, "Tái khám tăng huyết áp", doctor_note="Huyết áp 135/85. Giữ thuốc, tái khám sau 1 tháng."),
    appt("p-q02", "le-minh", 0, "07:15", "completed", "counter", 8, 3, "Hồi hộp, tim đập nhanh", doctor_note="Điện tim bình thường. Theo dõi thêm."),
    appt("p-q03", "le-minh", 0, "08:00", "checked_in", "web", 11, 5, "Khó thở khi leo dốc"),
    appt("p-q04", "le-minh", 0, "08:15", "confirmed", "ai_chat", 15, 4, "Hay hồi hộp về đêm"),
    appt("p-q05", "le-minh", 0, "08:30", "confirmed", "web", 17, 4, "Huyết áp cao khi khám sức khỏe công ty"),
    appt("p-q06", "le-minh", 0, "09:30", "confirmed", "ai_chat", 23, 2, "Phù chân buổi chiều"),
    appt("p-q07", "le-minh", 0, "10:00", "confirmed", "counter", 29, 1, "Tái khám bệnh mạch vành"),
    appt("p-q08", "le-minh", 0, "10:30", "confirmed", "web", 36, 1, "Tư vấn kết quả siêu âm tim"),
    # Bác sĩ khác trong ngày demo: đều có ca sáng vào T2, T3, T4, T6 như Lê Minh
    appt("p-q09", "hoang-yen", 0, "07:00", "no_show", "web", 5, 5, "Đeo Holter điện tim"),
    appt("p-q10", "hoang-yen", 0, "08:45", "cancelled", "ai_chat", 19, 3, "Tim đập không đều", cancel_reason="Đổi kế hoạch"),
    appt("p-q11", "nguyen-oanh", 0, "08:00", "confirmed", "counter", 40, 0, "Sốt nhẹ hai ngày"),
    appt("p-q12", "nguyen-oanh", 0, "09:15", "confirmed", "web", 33, 1, "Khám sức khỏe định kỳ"),
    appt("p-q09", "do-loan", 0, "10:15", "confirmed", "ai_chat", 38, 1, "Ho kéo dài hơn 3 tuần"),
]
appointments = {
    "demo": {"doctor_id": "le-minh", "session": "morning", "time": "07:40", "last_no": 41},
    "leaves": [{"doctor_id": "le-minh", "day": 7, "session": "full", "reason": "Nghỉ phép"}],
    "appointments": APPOINTMENTS,
}

# ---- Đánh giá (chỉ từ lượt khám đã hoàn thành) ----
COMMENTS = {
    5: ["Bác sĩ giải thích rất dễ hiểu, không vội vàng.", "Khám kỹ, hỏi bệnh cẩn thận. Đúng giờ hẹn.",
        "Rất tận tâm, dặn dò chi tiết cách dùng thuốc.", "Đặt lịch qua trợ lý AI nhanh, đến nơi không phải chờ lâu.",
        "Bác sĩ nhẹ nhàng, bé nhà mình không sợ.", "Tư vấn rõ ràng, không chỉ định xét nghiệm thừa."],
    4: ["Bác sĩ chuyên môn tốt, nhưng phải chờ khoảng 20 phút.", "Khám tốt, giá hợp lý. Bãi gửi xe hơi chật.",
        "Giải thích dễ hiểu, mong có thêm khung giờ buổi chiều.", "Hài lòng, chỉ có khâu thanh toán hơi lâu."],
    3: ["Chuyên môn ổn nhưng thời gian khám hơi ngắn.", "Chờ lâu hơn giờ hẹn gần 40 phút."],
    2: ["Chờ quá lâu, chưa được giải thích kết quả kỹ."],
    1: ["Đến đúng giờ nhưng phải chờ hơn 1 tiếng, không được báo trước."],
}
AGES = ["25 tuổi", "31 tuổi", "34 tuổi", "38 tuổi", "42 tuổi", "47 tuổi", "53 tuổi", "60 tuổi", "phụ huynh bé 4 tuổi", "phụ huynh bé 7 tuổi"]
INITIALS = "ABCDGHKLMNPQTVX"
WEEKDAYS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]


def back_to_shift(doc, day):
    """Lùi tới ngày gần nhất bác sĩ có ca. Không gọi random để các giá trị sinh sau giữ nguyên."""
    while WEEKDAYS[day.weekday()] not in doc["weekly_schedule"]:
        day -= timedelta(days=1)
    return day


reviews = []
for doc in doctors:
    n = random.randint(4, 7) if not doc["in_figma"] else random.randint(8, 12)
    for k in range(n):
        star = random.choices([5, 4, 3, 2, 1], weights=[72, 20, 5, 2, 1])[0]
        if doc["department_id"] != "nhi":
            pool = [c for c in COMMENTS[star] if "bé" not in c]
        else:
            pool = COMMENTS[star]
        d = back_to_shift(doc, TODAY - timedelta(days=random.randint(3, 200)))
        sub = lambda base: max(1, min(5, base + random.choice([0, 0, 0, -1, 1])))
        reviews.append({
            "id": f"rv-{doc['id']}-{k + 1}", "doctor_id": doc["id"], "rating": star,
            "criteria": {"chuyen_mon": sub(star), "thai_do": sub(star), "giai_thich": sub(star), "thoi_gian_cho": sub(star - (1 if star >= 4 and random.random() < 0.3 else 0))},
            "comment": random.choice(pool or COMMENTS[star]),
            "author_label": f"{random.choice(['Anh', 'Chị', 'Cô', 'Chú'])} {random.choice(INITIALS)}., {random.choice(AGES if doc['department_id'] == 'nhi' else AGES[:8])}",
            "visit_date": d.isoformat(), "status": random.choices(["approved", "pending", "hidden"], weights=[90, 7, 3])[0],
        })

# Tổng hợp điểm: số lượt đánh giá tổng (đã duyệt) + phân bố sao. reviews.json chỉ là các nhận xét mẫu.
FIXED_SUMMARY = {"le-minh": (128, 4.9), "tran-ha": (86, 4.8), "pham-quang": (152, 4.9), "nguyen-lan": (97, 4.9)}
for doc in doctors:
    count, avg = FIXED_SUMMARY.get(doc["id"], (random.randint(18, 140), round(random.uniform(4.4, 4.9), 1)))
    # phân bố sao khớp điểm trung bình
    p5 = max(0.5, min(0.95, (avg - 4.0) * 0.9 + 0.12 + 0.05))
    rest = 1 - p5
    dist_p = [p5, rest * 0.68, rest * 0.2, rest * 0.08, rest * 0.04]
    dist = [round(count * x) for x in dist_p]
    dist[0] += count - sum(dist)
    # Phân bố phải tính ra đúng điểm hiển thị, để điểm không nhảy khi admin duyệt thêm đánh giá.
    while abs((gap := sum(n * star for n, star in zip(dist, (5, 4, 3, 2, 1))) / count - avg)) >= 0.05:
        source, target = (0, 1) if gap > 0 else (max(i for i in range(5) if dist[i]), 0)
        dist[source] -= 1
        dist[target] += 1
    doc["rating"] = avg
    doc["review_count"] = count
    doc["rating_distribution"] = dict(zip(["5", "4", "3", "2", "1"], dist))

for dep in departments:
    dep["doctor_count"] = sum(1 for d in doctors if d["department_id"] == dep["id"])

# Đổi sang tên và giá trị của CSDL (docs/HOP-DONG-KY-THUAT.md mục 3, 4).
SESSIONS = {"sang": "morning", "chieu": "afternoon"}
for doc in doctors:
    dept_name = dept_map[doc["department_id"]][1]
    doc["gender"] = {"nam": "male", "nữ": "female"}[doc["gender"]]
    doc["position"] = doc["position"] or f"Bác sĩ khoa {dept_name}"
    doc["photo_url"] = f"/images/doctors/{doc['id']}.webp" if doc.pop("in_figma") else None
    del doc["photo"]
    doc["shifts"] = [{"weekday": DAYS.index(day) + 1, "session": SESSIONS[part]}
                     for day, parts in doc.pop("weekly_schedule").items() for part in parts]


def dump(name, data):
    (OUT / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


dump("hospital", {**HOSPITAL, "policies": POLICIES})
dump("departments", departments)
dump("doctors", doctors)
dump("services", services)
dump("patients", patients)
dump("appointments", appointments)
dump("reviews", reviews)
print(f"departments={len(departments)} doctors={len(doctors)} services={len(services)} reviews={len(reviews)}")
