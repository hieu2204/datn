"""Ma trận quyền: mọi endpoint của hợp đồng × 7 người gọi, tự sinh từ bảng mục 8.

Với mỗi endpoint: ai không có quyền phải bị chặn đúng mã và CSDL không đổi; người cùng vai trò nhưng
không sở hữu phải nhận 404; người có quyền phải làm được thật. Mọi phản hồi được soi chuỗi mồi.
"""

import json
import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.core.security import GUEST_COOKIE, hash_token
from app.enums import Role
from app.main import create_app
from app.models import (
    AuditLog,
    Base,
    Conversation,
    DoctorLeave,
    Holiday,
    KbDocument,
    LinkRequest,
    Message,
    Notification,
    Otp,
    Outbox,
    Payment,
    Review,
    Service,
    SlotClaim,
    ToolLog,
)
from tests.contract import from_contract
from tests.g2.helpers import NOW, TODAY, at, book

CONTRACT = from_contract()
CASES = sorted(CONTRACT)
CRITERIA = {"chuyen_mon": 5, "thai_do": 5, "giai_thich": 5, "thoi_gian_cho": 4}

# Chuỗi mồi trong dữ liệu của An → người được phép thấy (dev/mailbox là hộp thư giả công khai).
NAME, EMAIL = "Mồi Họ Tên", "moi-email@antam.example"
PHONE, NOTE, REASON = "0987654321", "MOI-GHI-CHU", "MOI-LY-DO"
QR, OTP_CODE, CHAT = "MOI-QR-TOKEN", "739182", "MOI-CHAT"
VISIBLE = {
    NAME: {"an", "reception", "minh", "admin"},
    EMAIL: {"an", "admin"},
    REASON: {"an", "minh"},
    NOTE: {"minh"},
    QR: {"an"},
    CHAT: {"an", "admin"},
    PHONE: set(),
    OTP_CODE: set(),
    "argon2": set(),
}

# Nơi duy nhất trả số điện thoại đầy đủ.
PHONE_SHAPE = "/staff/patients/{}/phone"

# Trạng thái của lịch hẹn mẫu để endpoint chạy được tới cùng.
STATUS = {
    "/staff/check-in": "confirmed",
    "/staff/appointments/{}/start": "checked_in",
    "/staff/appointments/{}/note": "in_progress",
    "/staff/appointments/{}/complete": "in_progress",
    "/staff/appointments/{}/services": "in_progress",
    "/staff/appointments/{}/payment": "completed",
    "/staff/appointments/{}/payment/cancel": "completed",
    "/appointments/{}/payment": "completed",
    "/staff/appointments/{}/payment/void": "completed",
    "/staff/appointments/{}/result": "completed",
    "/appointments/{}/result": "completed",
    "/appointments/{}/review": "completed",
    "/appointments/{}/queue": "checked_in",
    "/me/delete": "completed",
    "/staff/appointments/{}/arrived": "no_show",
    "/staff/appointments/{}/excuse-no-show": "no_show",
}
# Endpoint mà cùng vai trò nhưng khác chủ phải nhận 404.
PATIENT_OWNED = re.compile(r"^/(patients|holds|appointments|chat/conversations)/\{\}")
DOCTOR_OWNED = re.compile(r"^/staff/appointments/\{\}")


@pytest.fixture(scope="module")
def dev_app():
    return create_app("dev")


# Ảnh PNG 2x2 hợp lệ.
PHOTO = (
    "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAE0lEQVR4nGP8"
    "//8/AwMDEwMYAAAkBgMBXaJOiAAAAABJRU5ErkJggg=="
)


@pytest.fixture
def world(
    upload_dir,
    db,
    dev_app,
    login,
    new_client,
    make_account,
    make_patient,
    make_doctor,
    freeze_clock,
):
    """world(method, shape) → (người gọi, tham số đường dẫn, thân yêu cầu)."""
    freeze_clock(NOW)

    def build(method, shape):
        minh_doctor, lan_doctor = make_doctor(), make_doctor("nguyen-lan", name="Nguyễn Lan")
        people = {"guest": new_client(dev_app)}
        for key, role, fields in (
            ("an", "patient", {"email": EMAIL, "full_name": NAME, "phone": PHONE}),
            ("binh", "patient", {}),
            ("reception", "receptionist", {}),
            ("minh", "doctor", {"doctor_id": minh_doctor.id}),
            ("lan", "doctor", {"doctor_id": lan_doctor.id}),
            ("admin", "admin", {}),
        ):
            people[key] = login(make_account(role, **fields), app=dev_app)
        an = people["an"].account
        make_patient(people["binh"].account)
        me = make_patient(an, full_name=NAME, phone=PHONE, bhyt_masked="DN40xxxxxxxxx21")
        child = make_patient(an, full_name=f"{NAME} Con", relation="child", phone=PHONE)

        status = STATUS.get(shape, "confirmed")
        today = status != "confirmed" or shape == "/staff/check-in"
        item = book(
            db,
            me,
            minh_doctor,
            at("08:00") if today else at("09:00", 1),
            status=status,
            reason=REASON,
            doctor_note=NOTE,
            completed_at=NOW if status == "completed" else None,
        )
        item.qr_token = QR
        if shape == "/staff/appointments/{}/payment/void":
            db.add(
                Payment(
                    appointment_id=item.id,
                    items=[],
                    amount=1000,
                    charge_amount=1000,
                    method="cash",
                    status="paid",
                    paid_at=NOW,
                    created_at=NOW,
                )
            )
        if shape == "/staff/attention":
            item.needs_action_reason, item.needs_action_at = "doctor_leave", NOW
        moving = shape == "/appointments/{}/reschedule"
        hold = SlotClaim(
            doctor_id=minh_doctor.id,
            starts_at=at("10:00", 1),
            hold_id="giu-cho-cua-an",
            account_id=an.id,
            for_appointment_id=item.id if moving else None,
            expires_at=NOW + timedelta(minutes=5),
            created_at=NOW,
        )
        if (method, shape) != ("POST", "/holds"):
            db.add(hold)
        times = {"created_at": NOW, "updated_at": NOW}
        guide = KbDocument(
            id="bhyt-2025",
            title="BHYT",
            kind="regulation",
            status="needs_check",
            ai_use="cite",
            source_label="",
            sources=[],
            summary="",
            body_md="# BHYT",
            slug=None,
            updated_at=NOW,
        )
        article = KbDocument(
            id="bai-viet",
            title="Bài viết",
            kind="article",
            status="unreviewed",
            ai_use="link_only",
            source_label="",
            sources=[],
            summary="",
            body_md="Nội dung",
            slug="bai-viet",
            read_minutes=2,
            updated_at=NOW,
        )
        chat = Conversation(
            account_id=an.id,
            title=CHAT,
            triage_level="normal",
            engine="basic",
            prompt_version="1",
            **times,
        )
        review = Review(
            doctor_id=minh_doctor.id,
            account_id=an.id,
            rating=5,
            criteria=CRITERIA,
            comment="Tốt",
            author_label="Anh A., 34 tuổi",
            visit_date=TODAY,
            status="pending",
            created_at=NOW,
        )
        leave = DoctorLeave(
            doctor_id=minh_doctor.id,
            date=TODAY + timedelta(days=9),
            session="full",
            reason="Hội thảo",
            created_at=NOW,
        )
        letter = Outbox(
            kind="otp",
            to_email=EMAIL,
            subject="Mã xác thực",
            html=OTP_CODE,
            text=OTP_CODE,
            dedupe_key="moi",
            status="pending",
            next_attempt_at=NOW + timedelta(days=9),
            is_secret=True,
            account_id=an.id,
            created_at=NOW,
        )
        notice = Notification(
            account_id=an.id, kind="x", title=NAME, body=NAME, dedupe_key="moi", created_at=NOW
        )
        otp = Otp(
            email=EMAIL,
            purpose="login",
            code_hash="x",
            expires_at=datetime.now(UTC),
            created_at=datetime.now(UTC),
        )
        db.add(
            Service(
                code="KB-THU",
                group_name="Khám bệnh",
                name="Khám thử",
                price=1000,
                bhyt="yes",
                sort_order=1,
            )
        )
        db.add_all([guide, article, chat, review, leave, letter, notice, otp])
        db.add(Holiday(date=TODAY + timedelta(days=20), name="Lễ"))
        db.flush()
        db.add(Message(conversation_id=chat.id, seq=1, role="user", content=CHAT, created_at=NOW))
        db.add(
            ToolLog(
                conversation_id=chat.id,
                name="find_doctors",
                input={},
                output={},
                ok=True,
                latency_ms=1,
                created_at=NOW,
            )
        )
        request_id = "yeu-cau-noi"
        if shape.startswith("/admin/link-requests"):
            walk_in = make_patient(None, full_name="Người Tại Quầy")
            db.add(
                LinkRequest(
                    id=request_id,
                    patient_id=walk_in.id,
                    account_id=people["binh"].account.id,
                    status="pending",
                    requested_by=people["reception"].account.id,
                    requested_at=NOW,
                )
            )
        db.commit()

        first = {
            "departments": "tim-mach",
            "doctors": minh_doctor.id,
            "articles": "bai-viet",
            "guides": "bhyt-2025",
            "patients": me.id if shape.startswith("/staff") or method != "DELETE" else child.id,
            "holds": hold.hold_id,
            "appointments": item.code,
            "reviews": review.id,
            "holidays": (TODAY + timedelta(days=20)).isoformat(),
            "conversations": chat.id,
            "kb": "bhyt-2025",
            "ai-logs": chat.id,
            "accounts": people["reception"].account.id,
            "services": "KB-THU",
            "link-requests": request_id,
            "mailbox": letter.id,
        }
        photo = "0" * 32 + ".webp"
        (upload_dir / "doctors").mkdir(exist_ok=True)
        (upload_dir / "doctors" / photo).write_bytes(b"webp")
        if shape == "/media/doctors/{}":
            first["doctors"] = photo
        parts = shape.split("/")
        values = [
            leave.id if parts[index - 1] == "leaves" else first[parts[index - 1]]
            for index, part in enumerate(parts)
            if part == "{}"
        ]
        slot = {"doctor_id": minh_doctor.id, "starts_at": at("14:00", 1).isoformat()}
        doctor_body = {
            "PATCH /admin/doctors/{}": {"fee": 1000},
            "POST /me/delete": {"password": "matkhau123"},
            "PUT /admin/doctors/{}/photo": {"image": PHOTO},
            "PUT /admin/doctors/{}/shifts": {
                "shifts": [{"weekday": 1, "session": "morning"}],
                "force": True,
            },
            "POST /admin/doctors/{}/leaves/preview": {"date": "2026-12-30", "session": "full"},
            "POST /admin/doctors/{}/leaves": {
                "date": "2026-12-30",
                "session": "full",
                "reason": "Bận",
            },
        }
        document = {
            "title": "Mới",
            "kind": "guide",
            "status": "approved",
            "ai_use": "cite",
            "source_label": "",
            "body_md": "# A\nNội dung",
        }
        bodies = doctor_body | {
            "POST /auth/register": {
                "full_name": "Người Mới",
                "email": "moi-tinh@antam.example",
                "phone": "0911111111",
                "password": "matkhau123",
                "consent": True,
                "health_consent": True,
            },
            "POST /auth/send-otp": {"email": "la@antam.example", "purpose": "login"},
            "POST /auth/verify-otp": {
                "email": "la@antam.example",
                "purpose": "login",
                "code": "000000",
            },
            "POST /auth/login": {
                "email": people["binh"].account.email,
                "password": "matkhau123",
                "remember": False,
            },
            "POST /auth/staff/login": {
                "email": people["admin"].account.email,
                "password": "matkhau123",
            },
            "POST /auth/reset-password": {"reset_token": "a.1.b", "new_password": "matkhau456"},
            "POST /auth/google/complete": {
                "full_name": "Người Mới",
                "phone": "0911111111",
                "consent": True,
                "health_consent": True,
            },
            "PATCH /me": {"phone": "0911111112"},
            "POST /me/change-password": {
                "current_password": "matkhau123",
                "new_password": "matkhau456",
            },
            "POST /me/ai-consent": {"accepted": True},
            "POST /patients": {
                "full_name": "Bé Mới",
                "relation": "other",
                "dob": "2020-01-01",
                "gender": "male",
            },
            "PATCH /patients/{}": {"gender": "female"},
            "POST /holds": slot,
            "POST /appointments": {
                "hold_id": hold.hold_id,
                "patient_id": me.id,
                "use_bhyt": False,
                "remind_email": False,
                "policy_accepted": True,
            },
            "POST /appointments/{}/cancel": {},
            "POST /appointments/{}/reschedule": {"hold_id": hold.hold_id},
            "POST /appointments/{}/review": {
                "rating": 5,
                "criteria": CRITERIA,
                "comment": "Tốt",
            },
            "POST /notifications/read": {"ids": [notice.id]},
            "POST /staff/appointments/search": {"q": NAME},
            "POST /staff/appointments": slot | {"patient_id": me.id, "use_bhyt": False},
            "POST /staff/appointments/{}/cancel": {"reason": "Bác sĩ nghỉ"},
            "POST /staff/appointments/{}/reschedule": {
                "starts_at": at("14:00", 1).isoformat(),
                "reason": "Người bệnh gọi",
            },
            "POST /staff/check-in": {"code": item.code},
            "PUT /staff/appointments/{}/note": {"doctor_note": NOTE},
            "POST /staff/appointments/{}/complete": {"doctor_note": NOTE},
            "POST /staff/patients/search": {"q": NAME},
            "PUT /staff/appointments/{}/services": {"items": []},
            "POST /staff/appointments/{}/payment": {"method": "cash"},
            "POST /staff/appointments/{}/payment/void": {"reason": "Bấm nhầm"},
            "PUT /staff/appointments/{}/result": {"diagnosis": "Khỏe"},
            "PUT /appointments/{}/notify-earlier": {"enabled": True},
            "POST /staff/patients/{}/link": {"email": EMAIL},
            "POST /staff/accounts/lookup": {"email": "khong-co@antam.example"},
            "PATCH /staff/patients/{}": {"full_name": "Người Được Sửa"},
            "POST /staff/appointments/{}/arrived": {"reason": "Quầy quên check-in"},
            "POST /staff/appointments/{}/excuse-no-show": {"reason": "Quầy quên check-in"},
            "POST /admin/link-requests/{}/reject": {"reason": "Sai người"},
            "POST /admin/accounts": {
                "email": "nhanvien-moi@antam.example",
                "full_name": "Nhân Viên Mới",
                "role": "receptionist",
            },
            "PATCH /admin/accounts/{}": {"full_name": "Tên Mới"},
            "POST /admin/departments": {
                "name": "Khoa Thử",
                "short_name": "Thử",
                "group": "Nội",
                "location": "Tầng 1",
                "description": "Mô tả",
                "symptoms": ["mệt"],
            },
            "PATCH /admin/departments/{}": {"location": "Tầng 9"},
            "POST /admin/doctors": {
                "name": "Người Thử",
                "title": "BS",
                "gender": "male",
                "department_id": "tim-mach",
                "years_experience": 3,
                "position": "Bác sĩ",
                "focus": [],
                "fee": 100000,
                "accepts_bhyt": True,
                "room": "P1",
                "bio": "",
            },
            "POST /admin/services": {
                "code": "KB-MOI",
                "group_name": "Khám bệnh",
                "name": "Khám mới",
                "price": 2000,
                "bhyt": "no",
            },
            "PATCH /admin/services/{}": {"price": 3000},
            "PUT /admin/settings": {"booking": {"hold_minutes": 11}},
            "PATCH /admin/reviews/{}": {"status": "approved"},
            "POST /admin/holidays": {"date": "2027-01-20", "name": "Lễ mới"},
            "POST /admin/kb": document,
            "PUT /admin/kb/{}": document,
            "POST /admin/kb/search": {"q": "bhyt"},
            "POST /triage/check": {"text": "đau đầu"},
            "POST /chat/messages": {
                "conversation_id": None,
                "client_message_id": "12345678-abcd",
                "text": "Xin chào",
            },
        }
        return people, values, bodies.get(f"{method} {shape}")

    return build


ROLE_OF = {
    "guest": None,
    "an": Role.patient,
    "binh": Role.patient,
    "reception": Role.receptionist,
    "minh": Role.doctor,
    "lan": Role.doctor,
    "admin": Role.admin,
}
# Đúng quyền nhưng thân mẫu cố ý không hợp lệ về nghiệp vụ.
EXPECTED_REFUSAL = {
    ("POST", "/auth/verify-otp"): "OTP_EXPIRED",
    ("POST", "/auth/reset-password"): "RESET_TOKEN_INVALID",
    ("POST", "/auth/google/complete"): "GOOGLE_EXPIRED",
    # Hồ sơ mẫu đã có tài khoản.
    ("POST", "/staff/patients/{}/link"): "VALIDATION_ERROR",
    # Hồ sơ mẫu do người bệnh tự tạo, không phải quầy nối.
    ("DELETE", "/staff/patients/{}/link"): "VALIDATION_ERROR",
    ("POST", "/staff/accounts/lookup"): "VALIDATION_ERROR",
    # Hồ sơ mẫu đã có tài khoản.
    ("PATCH", "/staff/patients/{}"): "INVALID_STATE",
}
IGNORED_TABLES = {"sessions", "audit_logs", "rate_limits"}


def snapshot(db):
    db.rollback()
    rows = "coalesce(string_agg(t::text, chr(10) ORDER BY t::text), '')"
    return {
        table.name: db.scalar(text(f'SELECT md5({rows}) FROM "{table.name}" t'))
        for table in Base.metadata.sorted_tables
        if table.name not in IGNORED_TABLES
    }


def assert_no_leak(who, shape, response):
    if shape.startswith("/dev/"):
        return
    body = response.text
    # JSON có thể mã hóa \\u, nên so cả bản đã giải mã.
    if body and response.headers.get("content-type") == "application/json":
        body = json.dumps(response.json(), ensure_ascii=False)
    for bait, allowed in VISIBLE.items():
        if bait == PHONE and shape == PHONE_SHAPE:
            allowed = {"reception"}
        assert bait not in body or who in allowed, f"{who} thấy {bait!r} ở {shape}"


@pytest.mark.parametrize(("method", "shape"), CASES, ids=[" ".join(case) for case in CASES])
def test_endpoint(method, shape, world, db):
    rule = CONTRACT[method, shape]
    people, values, body = world(method, shape)
    path = "/api/v1" + shape.replace("{}", "%s") % tuple(values)

    def call(who):
        response = people[who].request(method, path, json=body, follow_redirects=False)
        assert response.status_code < 500, (who, response.text)
        assert_no_leak(who, shape, response)
        return response

    def allowed(role):
        return role in rule.roles or (rule.public and (role is None or not rule.roles))

    owned = {
        who
        for who, pattern in (
            ("binh", PATIENT_OWNED),
            ("guest", PATIENT_OWNED),
            ("lan", DOCTOR_OWNED),
        )
        if pattern.match(shape) and allowed(ROLE_OF[who])
    }
    before = snapshot(db)
    for who, role in ROLE_OF.items():
        if allowed(role) and who not in owned:
            continue
        response = call(who)
        code = response.json()["code"]
        if who in owned:
            assert (response.status_code, code) == (404, "NOT_FOUND"), who
        elif role is None:
            assert (response.status_code, code) == (401, "UNAUTHENTICATED"), who
        else:
            assert (response.status_code, code) == (403, "FORBIDDEN"), who
    assert snapshot(db) == before, "yêu cầu bị từ chối vẫn đổi dữ liệu"

    # Người có quyền: chủ dữ liệu gọi trước, vì có thao tác chỉ làm được một lần.
    entitled = [who for who, role in ROLE_OF.items() if allowed(role) and who not in owned]
    preferred = next(who for who in ("an", "minh", "reception", "admin") if who in entitled)
    first = call(preferred)
    if refusal := EXPECTED_REFUSAL.get((method, shape)):
        assert first.json()["code"] == refusal
    else:
        assert first.status_code == rule.status, first.text
    for who in entitled:
        if who != preferred:
            assert call(who).status_code not in (401, 403), who


@pytest.fixture
def pair(world):
    """An, Bình và mã dữ liệu của An, để thử mã người khác nằm trong thân yêu cầu."""

    def create(method="POST", shape="/appointments"):
        people, values, body = world(method, shape)
        return people["an"], people["binh"], values, body

    return create


def refused(response):
    assert (response.status_code, response.json()["code"]) == (404, "NOT_FOUND"), response.text


def test_foreign_ids_in_the_body(pair, db):
    an, binh, _, body = pair()
    before = snapshot(db)
    # Giữ chỗ của người khác.
    refused(binh.post("/api/v1/appointments", json=body))
    # Đổi lịch của người khác, mã lịch đoán được.
    code = an.get("/api/v1/appointments").json()["items"][0]["code"]
    slot = {"doctor_id": "le-minh", "starts_at": at("15:00", 1).isoformat()}
    refused(binh.post("/api/v1/holds", json=slot | {"for_appointment_code": code}))
    # Đánh dấu thông báo của người khác.
    notice = an.get("/api/v1/notifications").json()["items"][0]["id"]
    binh.post("/api/v1/notifications/read", json={"ids": [notice]})
    # Viết tiếp vào hội thoại của người khác.
    chat = an.get("/api/v1/chat/conversations").json()["items"][0]["id"]
    message = {"conversation_id": chat, "client_message_id": "12345678-abcd", "text": "Xin chào"}
    refused(binh.post("/api/v1/chat/messages", json=message))
    assert snapshot(db) == before

    # Giữ chỗ của mình nhưng hồ sơ, hội thoại của người khác.
    hold = binh.post("/api/v1/holds", json=slot)
    assert hold.status_code == 201
    mine = body | {"hold_id": hold.json()["hold_id"]}
    refused(binh.post("/api/v1/appointments", json=mine))
    own_patient = binh.get("/api/v1/patients").json()["items"][0]["id"]
    refused(
        binh.post(
            "/api/v1/appointments", json=mine | {"patient_id": own_patient, "conversation_id": chat}
        )
    )


def test_guests_do_not_share_conversations(new_client, dev_app, db, clean_db):
    mine, other = new_client(dev_app), new_client(dev_app)
    message = {"conversation_id": None, "client_message_id": "12345678-abcd", "text": "Xin chào"}
    assert mine.post("/api/v1/chat/messages", json=message).status_code == 200
    (item,) = mine.get("/api/v1/chat/conversations").json()["items"]
    path = f"/api/v1/chat/conversations/{item['id']}"
    refused(other.get(path))
    # Mã khách lưu trong CSDL không dùng làm cookie được.
    other.cookies.set(GUEST_COOKIE, hash_token(mine.cookies[GUEST_COOKIE]))
    refused(other.get(path))
    refused(other.delete(path))
    assert other.get("/api/v1/chat/conversations").json()["items"] == []


def test_audit_has_ids_only(world, db):
    """Nhật ký ghi ai xem hồ sơ nào, không chép tên, SĐT hay từ khóa tìm kiếm."""
    people, (code,), _ = world("GET", "/staff/appointments/{}")
    desk = people["reception"]
    found = desk.post("/api/v1/staff/patients/search", json={"q": PHONE}).json()["items"]
    assert len(found) == 2
    assert desk.get(f"/api/v1/staff/patients/{found[0]['id']}").status_code == 200
    assert people["minh"].get(f"/api/v1/staff/appointments/{code}").status_code == 200
    phone = desk.post(f"/api/v1/staff/patients/{found[0]['id']}/phone")
    assert phone.json() == {"phone": PHONE}
    for q in (NAME, PHONE):
        desk.post("/api/v1/staff/appointments/search", json={"q": q})
    assert desk.get("/api/v1/staff/queue").status_code == 200
    rows = db.query(AuditLog).all()
    assert sorted(row.action for row in rows) == [
        "reveal_phone",
        "search_appointment",
        "search_patient",
        "search_patient",
        "view_appointment",
        "view_patient",
        "view_queue",
    ]
    stored = " ".join(f"{row.action} {row.entity} {row.entity_id} {row.detail}" for row in rows)
    assert not [bait for bait in (NAME, PHONE, EMAIL, REASON, NOTE) if bait in stored]
