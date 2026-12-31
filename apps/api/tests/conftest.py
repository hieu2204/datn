"""Khung test chung.

CSDL test được tạo lại một lần mỗi lượt chạy, tên suy từ thư mục được chạy:
    pytest tests/g2        → antam_test_g2
    pytest (cả bộ)         → antam_test_all
Đặt ANTAM_TEST_DB để tự chọn tên.

Fixture hay dùng (đều xóa sạch dữ liệu trước mỗi test, trừ khi có marker keep_db):
    db                     Session; tự `db.commit()` khi cần cho API thấy dữ liệu
    client                 TestClient của khách, đã có Origin đúng
    make_account(role)     tạo tài khoản; make_patient(account); make_doctor()
    login(role | account)  TestClient đã đăng nhập, có thuộc tính .account
    set_clock(giờ)         đặt đồng hồ nghiệp vụ, đồng hồ vẫn chạy
    freeze_clock(giờ)      đứng đồng hồ nghiệp vụ, dùng cho ca ranh giới
    rate_limit_on          bật giới hạn tần suất (mặc định tắt trong test)
"""

import os
import re
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from typing import Any

import pytest

# Không import `app` ở đầu tệp: cấu hình phải được đặt trước trong pytest_configure.


def _database_name(args: list[str]) -> str:
    packages = {
        match.group(1) for arg in args if (match := re.search(r"tests[/\\](g[0-9])\b", str(arg)))
    }
    if len(packages) == 1:
        return f"antam_test_{packages.pop()}"
    return "antam_test_all"


def pytest_configure(config: pytest.Config) -> None:
    from dotenv import dotenv_values
    from sqlalchemy import make_url

    name = os.environ.get("ANTAM_TEST_DB") or _database_name(config.args)
    if not name.startswith("antam_test_"):
        raise pytest.UsageError("ANTAM_TEST_DB phải bắt đầu bằng antam_test_")

    env_file = os.path.join(os.path.dirname(__file__), "..", "..", "..", ".env")
    base_url = os.environ.get("DATABASE_URL") or dotenv_values(env_file).get("DATABASE_URL")
    if not base_url:
        raise pytest.UsageError("Chưa có .env, chạy: python scripts/init_env.py")
    test_url = make_url(base_url).set(database=name)
    os.environ.update(
        APP_ENV="test",
        DATABASE_URL=test_url.render_as_string(hide_password=False),
        WEB_ORIGIN="http://localhost:3100",
        COOKIE_SECURE="false",
        RATE_LIMIT_ENABLED="false",
        # Test không bao giờ được gọi API thật.
        ANTHROPIC_API_KEY="",
        # Chi phí trong test tính theo model này, không theo AI_MODEL trong .env.
        AI_MODEL="claude-opus-5-6",
        # .env của máy có thể bật gửi thật; test không được gửi thư ra ngoài.
        MAIL_MODE="outbox",
        SMTP_HOST="",
        GOOGLE_CLIENT_ID="",
        GOOGLE_CLIENT_SECRET="",
        # Test không được gọi payOS thật; test thanh toán dùng client giả.
        PAYOS_CLIENT_ID="",
        PAYOS_API_KEY="",
        PAYOS_CHECKSUM_KEY="",
        PAYOS_TEST_AMOUNT="",
    )


def pytest_report_header() -> str:
    from app.core.db import engine

    return f"CSDL test: {engine.url.database}"


@pytest.fixture(scope="session")
def database() -> Iterator[str]:
    """Tạo lại CSDL test bằng migration thật, trả về tên."""
    from app import testdb
    from app.core.db import engine

    name = engine.url.database
    testdb.recreate(name)
    yield name
    engine.dispose()


@pytest.fixture(scope="session")
def wipe_db(database: str) -> Callable[[], None]:
    """Hàm xóa mọi dòng. DELETE nhanh hơn TRUNCATE nhiều lần khi bảng gần như trống."""
    from sqlalchemy import text

    from app.core.db import engine
    from app.models import Base

    statement = text(
        ";".join(f'DELETE FROM "{table.name}"' for table in reversed(Base.metadata.sorted_tables))
    )

    def wipe() -> None:
        with engine.begin() as connection:
            connection.execute(statement)

    return wipe


@pytest.fixture
def clean_db(request: pytest.FixtureRequest, wipe_db: Callable[[], None]) -> None:
    if request.node.get_closest_marker("keep_db") is None:
        wipe_db()


@pytest.fixture
def db(clean_db: None) -> Iterator[Any]:
    from app.core.db import SessionLocal

    with SessionLocal() as session:
        yield session


@pytest.fixture(scope="session")
def api() -> Any:
    from app.main import app

    return app


@pytest.fixture
def new_client(api: Any, clean_db: None) -> Iterator[Callable[..., Any]]:
    """Tạo thêm trình duyệt riêng (cookie riêng). `app=` để dùng ứng dụng khác."""
    from fastapi.testclient import TestClient

    clients = []

    def create(app: Any = None) -> TestClient:
        client = TestClient(app or api, headers={"Origin": "http://localhost:3100"})
        clients.append(client)
        return client

    yield create
    for client in clients:
        client.close()


@pytest.fixture
def client(new_client: Callable[..., Any]) -> Any:
    return new_client()


@pytest.fixture
def dev_client(new_client: Callable[..., Any]) -> Any:
    """Ứng dụng ở APP_ENV=dev, có các route /dev."""
    from app.main import create_app

    return new_client(create_app("dev"))


TEST_PASSWORD = "matkhau123"


@pytest.fixture(scope="session")
def password_hash() -> str:
    from app.core.security import hash_password

    return hash_password(TEST_PASSWORD)


@pytest.fixture
def make_account(db: Any, password_hash: str) -> Callable[..., Any]:
    """make_account("patient", email=..., ...) → Account đã commit. Mật khẩu: matkhau123."""
    from app.enums import AccountStatus, Role
    from app.models import Account, new_id

    def create(role: str = "patient", **fields: Any) -> Account:
        now = datetime.now(UTC)
        account_id = fields.pop("id", None) or f"acc-{new_id()[:12]}"
        values = {
            "email": f"{account_id}@antam.example",
            "password_hash": password_hash,
            "full_name": "Người Thử",
            "phone": "0912345678",
            "status": AccountStatus.active,
            "email_verified_at": now,
            "consent_at": now,
            "consent_version": "test",
            "created_at": now,
        } | fields
        account = Account(id=account_id, role=Role(role), **values)
        db.add(account)
        db.commit()
        return account

    return create


@pytest.fixture
def make_patient(db: Any) -> Callable[..., Any]:
    """make_patient(account, ...) → hồ sơ người khám đã commit."""
    from app.enums import Gender, Relation
    from app.models import Patient

    def create(account: Any = None, **fields: Any) -> Patient:
        values = {
            "account_id": account.id if account else None,
            "full_name": "Nguyễn Văn An",
            "relation": Relation.self,
            "dob": date(1992, 3, 12),
            "gender": Gender.male,
            "created_at": datetime.now(UTC),
        } | fields
        patient = Patient(**values)
        db.add(patient)
        db.commit()
        return patient

    return create


@pytest.fixture
def make_doctor(db: Any) -> Callable[..., Any]:
    """make_doctor("le-minh", shifts=[(1, "morning")]) → bác sĩ đã commit.

    Mặc định có ca sáng và chiều từ thứ Hai tới thứ Bảy, khoa `tim-mach`.
    """
    from app.core.text import fold
    from app.enums import Gender, Session
    from app.models import Department, Doctor, DoctorShift

    def create(
        doctor_id: str = "le-minh",
        *,
        department_id: str = "tim-mach",
        shifts: list[tuple[int, str]] | None = None,
        **fields: Any,
    ) -> Doctor:
        if db.get(Department, department_id) is None:
            db.add(
                Department(
                    id=department_id,
                    name="Tim mạch",
                    short_name="Tim mạch",
                    group_name="Nội",
                    location="Tầng 3, nhà B",
                    description="Khoa dùng cho test",
                    symptoms=["đau ngực"],
                    sort_order=1,
                    search_text="tim mach",
                )
            )
        name = fields.pop("name", "Lê Minh")
        values = {
            "name": name,
            "title": "ThS.BS",
            "display_name": f"ThS.BS {name}",
            "gender": Gender.male,
            "years_experience": 12,
            "position": "Bác sĩ",
            "focus": ["Tăng huyết áp"],
            "fee": 300_000,
            "accepts_bhyt": True,
            "bio": "Bác sĩ dùng cho test",
            "career": [],
            "education": [],
            "room": "P.301",
            "rating_distribution": {str(star): 0 for star in range(1, 6)},
            "search_text": fold(name),
        } | fields
        doctor = Doctor(id=doctor_id, department_id=department_id, **values)
        db.add(doctor)
        db.flush()
        if shifts is None:
            shifts = [(day, part) for day in range(1, 7) for part in ("morning", "afternoon")]
        db.add_all(
            DoctorShift(doctor_id=doctor_id, weekday=day, session=Session(part))
            for day, part in shifts
        )
        db.commit()
        return doctor

    return create


@pytest.fixture
def login(
    db: Any, new_client: Callable[..., Any], make_account: Callable[..., Any]
) -> Callable[..., Any]:
    """login("receptionist") hoặc login(account) → TestClient có sẵn phiên và `.account`.

    Đặt phiên thẳng vào CSDL nên không phụ thuộc API đăng nhập.
    """
    from app.core.security import SESSION_COOKIE, create_session

    def sign_in(who: Any = "patient", *, remember: bool = False, app: Any = None) -> Any:
        account = make_account(who) if isinstance(who, str) else who
        token = create_session(db, account, remember=remember)
        db.commit()
        client = new_client(app)
        client.cookies.set(SESSION_COOKIE, token)
        client.account = account
        return client

    return sign_in


@pytest.fixture
def set_clock(db: Any) -> Callable[[datetime], None]:
    """Đồng hồ nghiệp vụ nhảy tới `target` rồi chạy tiếp (mọi tiến trình đều thấy)."""
    from app.core import clock

    def apply(target: datetime) -> None:
        clock.set_offset(db, round((target - clock.real_now()).total_seconds()))
        db.commit()

    return apply


@pytest.fixture
def freeze_clock(monkeypatch: pytest.MonkeyPatch) -> Callable[[datetime], None]:
    """Đứng yên ở `target`; chỉ có tác dụng với mã gọi dạng `clock.now(db)`."""
    from app.core import clock

    def apply(target: datetime) -> None:
        assert target.tzinfo is not None, "Giờ test phải có múi giờ"
        monkeypatch.setattr(clock, "now", lambda db: target.astimezone(UTC))

    return apply


@pytest.fixture(autouse=True)
def upload_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> Any:
    """Test không ghi ảnh vào thư mục uploads/ thật."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    return tmp_path


@pytest.fixture(autouse=True)
def no_embedding_model(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    """Kết quả test không phụ thuộc máy có tải mô hình embedding hay chưa."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "embed_model_dir", tmp_path / "khong-co-mo-hinh")


@pytest.fixture
def rate_limit_on(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "rate_limit_enabled", True)
