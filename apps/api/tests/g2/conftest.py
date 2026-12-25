import pytest

from tests.g2.helpers import NOW


@pytest.fixture(autouse=True)
def frozen(freeze_clock):
    """Mặc định đứng ở 07:40 thứ Năm 24/12/2026; test ranh giới tự gọi lại với giờ khác."""
    freeze_clock(NOW)
    return freeze_clock


@pytest.fixture
def doctor(make_doctor):
    return make_doctor()


@pytest.fixture
def an(login, make_patient):
    """Bệnh nhân đã đăng nhập, có `.account` và `.patient`."""
    client = login("patient")
    client.patient = make_patient(client.account)
    return client


@pytest.fixture
def binh(login, make_patient):
    client = login("patient")
    client.patient = make_patient(client.account, full_name="Trần Quốc Bình")
    return client


@pytest.fixture
def hold(doctor):
    """hold(client, giờ) → phản hồi của POST /holds."""

    def call(client, starts_at, **fields):
        body = {"doctor_id": doctor.id, "starts_at": starts_at.isoformat()} | fields
        return client.post("/api/v1/holds", json=body)

    return call


@pytest.fixture
def confirm():
    def call(client, hold_id, **fields):
        body = {
            "hold_id": hold_id,
            "patient_id": client.patient.id,
            "use_bhyt": True,
            "remind_email": True,
            "policy_accepted": True,
        } | fields
        return client.post("/api/v1/appointments", json=body)

    return call


@pytest.fixture
def booked(hold, confirm):
    """booked(client, giờ) → lịch hẹn vừa đặt qua API."""

    def call(client, starts_at, **fields):
        response = hold(client, starts_at)
        assert response.status_code == 201, response.json()
        response = confirm(client, response.json()["hold_id"], **fields)
        assert response.status_code == 201, response.json()
        return response.json()

    return call
