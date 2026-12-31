"""Bác sĩ ghi dịch vụ, lễ tân thu phí. payOS được thay bằng bản giả."""

from datetime import timedelta

import pytest
from pydantic import SecretStr

from app import payos, worker
from app.core import clock
from app.core.config import settings
from app.enums import AppointmentStatus
from app.models import Payment, Service
from tests.g2.helpers import NOW, assert_error, at, book


class FakePayos:
    """Giữ trạng thái từng liên kết như payOS; `down` = mất mạng."""

    def __init__(self):
        self.links, self.down = {}, False

    def _check(self):
        if self.down:
            raise payos.PayosError("mất mạng")

    def create_link(self, order_code, amount, description, return_url, expires_at):
        self._check()
        self.links[order_code] = {"status": "PENDING", "amount": amount, "amountPaid": 0}
        return {
            "paymentLinkId": "link",
            "qrCode": "000201-qr",
            "bin": "970422",
            "accountNumber": "VQR1",
            "accountName": "BENH VIEN",
            "description": description,
        }

    def get_link(self, order_code):
        self._check()
        return dict(self.links[order_code])

    def cancel_link(self, order_code):
        self._check()
        self.links[order_code]["status"] = "CANCELLED"
        return dict(self.links[order_code])

    def pay(self, amount=None, status="PAID"):
        (link,) = [item for item in self.links.values() if item["status"] == "PENDING"]
        link.update(status=status, amountPaid=link["amount"] if amount is None else amount)


@pytest.fixture
def fake(monkeypatch):
    bank = FakePayos()
    for name in ("create_link", "get_link", "cancel_link"):
        monkeypatch.setattr(payos, name, getattr(bank, name))
    monkeypatch.setattr(settings, "payos_client_id", "id")
    monkeypatch.setattr(settings, "payos_api_key", SecretStr("key"))
    monkeypatch.setattr(settings, "payos_checksum_key", SecretStr("sum"))
    return bank


@pytest.fixture
def services(db):
    for code, group, price, price_from in (
        ("SA-TIM", "Siêu âm", 250_000, False),
        ("XN-MAU", "Xét nghiệm", 100_000, True),
        ("KB-TQ", "Khám bệnh", 150_000, True),
    ):
        db.add(
            Service(
                code=code,
                group_name=group,
                name=code,
                price=price,
                price_from=price_from,
                bhyt="yes",
                sort_order=1,
            )
        )
    db.commit()


@pytest.fixture
def desk(login):
    return login("receptionist")


@pytest.fixture
def minh(login, make_account, doctor):
    return login(make_account("doctor", doctor_id=doctor.id))


@pytest.fixture
def visit(db, an, doctor, services):
    def make(status=AppointmentStatus.completed, **fields):
        done = {"completed_at": NOW} if status == AppointmentStatus.completed else {}
        return book(db, an.patient, doctor, at("07:00"), status=status, **done | fields)

    return make


def url(item, suffix="payment", staff=True):
    prefix = "/api/v1/staff" if staff else "/api/v1"
    return f"{prefix}/appointments/{item.code}/{suffix}"


def record(client, item, *codes):
    body = {"items": [{"service_code": code, "quantity": 1} for code in codes]}
    return client.put(url(item, "services"), json=body)


def test_doctor_records_and_reception_sees_the_total(minh, desk, visit):
    item = visit(AppointmentStatus.in_progress)
    response = record(minh, item, "SA-TIM", "XN-MAU")
    assert response.status_code == 200, response.json()
    assert [line["service_code"] for line in response.json()["services"]] == ["SA-TIM", "XN-MAU"]
    assert response.json()["can_edit_services"]
    assert desk.get(url(item)).json()["amount"] == item.fee + 350_000


def test_exam_fee_group_and_duplicates_are_rejected(minh, visit):
    item = visit(AppointmentStatus.in_progress)
    for codes in (("KB-TQ",), ("SA-TIM", "SA-TIM"), ("KHONG-CO",)):
        assert_error(record(minh, item, *codes), "VALIDATION_ERROR")


def test_services_only_while_examining_or_unbilled(minh, desk, visit):
    item = visit()
    assert record(minh, item, "SA-TIM").status_code == 200
    assert desk.post(url(item), json={"method": "cash"}).status_code == 201
    assert_error(record(minh, item, "XN-MAU"), "INVALID_STATE")


def test_other_doctor_cannot_record(login, make_account, make_doctor, visit):
    item = visit(AppointmentStatus.in_progress)
    other = make_doctor("nguyen-lan", name="Nguyễn Lan")
    lan = login(make_account("doctor", doctor_id=other.id))
    assert_error(record(lan, item), "NOT_FOUND")


def test_cash_is_collected_once(desk, visit, an):
    item = visit()
    assert an.get(url(item, staff=False)).json()["lines"] == []
    response = desk.post(url(item), json={"method": "cash"})
    assert response.status_code == 201, response.json()
    assert response.json()["payment"]["status"] == "paid"
    assert_error(desk.post(url(item), json={"method": "cash"}), "INVALID_STATE")
    assert an.get(url(item, staff=False)).json()["amount"] == item.fee


def test_not_completed_cannot_be_billed(desk, visit):
    item = visit(AppointmentStatus.in_progress)
    assert_error(desk.post(url(item), json={"method": "cash"}), "INVALID_STATE")


def test_price_from_can_only_go_up(minh, desk, visit):
    item = visit()
    record(minh, item, "SA-TIM", "XN-MAU")
    for prices in ({"SA-TIM": 300_000}, {"XN-MAU": 90_000}, {"LA": 1}):
        body = {"method": "cash", "prices": prices}
        assert_error(desk.post(url(item), json=body), "VALIDATION_ERROR")
    body = {"method": "cash", "prices": {"XN-MAU": 120_000}}
    assert desk.post(url(item), json=body).json()["amount"] == item.fee + 370_000


def test_bhyt_needs_amount_and_note(desk, visit):
    item = visit(use_bhyt=True)
    assert_error(desk.post(url(item), json={"method": "cash"}), "VALIDATION_ERROR")
    body = {"method": "cash", "bhyt_amount": 0, "note": "Quỹ chi trả toàn bộ"}
    assert desk.post(url(item), json=body).json()["amount"] == 0


def test_qr_waits_for_full_payment(desk, visit, fake, monkeypatch):
    monkeypatch.setattr(settings, "payos_test_amount", 2000)
    item = visit()
    created = desk.post(url(item), json={"method": "qr"}).json()
    assert created["amount"] == item.fee
    assert created["payment"]["qr"]["amount"] == 2000
    again = desk.post(url(item), json={"method": "qr"}).json()
    assert again["payment"]["qr"]["description"] == created["payment"]["qr"]["description"]
    assert len(fake.links) == 1

    fake.pay(amount=1000)
    assert desk.get(url(item)).json()["payment"]["status"] == "pending"


def test_worker_records_a_payment_nobody_is_watching(db, desk, visit, fake):
    item = visit()
    desk.post(url(item), json={"method": "qr"})
    fake.pay()
    worker.reconcile_payments()
    assert db.query(Payment.status).scalar() == "paid"


def test_expired_qr_can_be_replaced(db, desk, visit, fake):
    item = visit()
    desk.post(url(item), json={"method": "qr"})
    payment = db.query(Payment).one()
    payment.expires_at = clock.real_now() - timedelta(seconds=1)
    db.commit()
    assert desk.get(url(item)).json()["payment"]["status"] == "expired"
    assert desk.post(url(item), json={"method": "cash"}).status_code == 201


def test_switch_to_cash_cancels_the_link_first(desk, visit, fake):
    item = visit()
    desk.post(url(item), json={"method": "qr"})
    assert_error(desk.post(url(item), json={"method": "cash"}), "INVALID_STATE")
    assert desk.post(url(item, "payment/cancel")).json()["payment"]["status"] == "cancelled"
    assert [link["status"] for link in fake.links.values()] == ["CANCELLED"]
    assert desk.post(url(item), json={"method": "cash"}).status_code == 201


def test_cancel_after_the_money_arrived_keeps_it(desk, visit, fake):
    item = visit()
    desk.post(url(item), json={"method": "qr"})
    fake.pay()
    assert desk.post(url(item, "payment/cancel")).json()["payment"]["status"] == "paid"


def test_payos_down_still_allows_cash(desk, visit, fake):
    item = visit()
    fake.down = True
    assert_error(desk.post(url(item), json={"method": "qr"}), "PAYMENT_UNAVAILABLE")
    assert desk.post(url(item), json={"method": "cash"}).status_code == 201


def test_without_keys_only_cash(desk, visit):
    item = visit()
    assert not desk.get(url(item)).json()["qr_enabled"]
    assert_error(desk.post(url(item), json={"method": "qr"}), "VALIDATION_ERROR")


def test_billing_list_puts_unpaid_first(desk, visit):
    item = visit()
    listed = desk.get("/api/v1/staff/payments").json()
    assert [row["appointment"]["code"] for row in listed["items"]] == [item.code]
    assert listed["items"][0]["amount"] == item.fee
    assert listed["items"][0]["payment"] is None


def test_other_patient_sees_nothing(binh, visit):
    assert_error(binh.get(url(visit(), staff=False)), "NOT_FOUND")
