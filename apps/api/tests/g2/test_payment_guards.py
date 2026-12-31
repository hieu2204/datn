"""Chặn thu quá tổng phiếu, nhật ký hủy phiếu, và tiền QR chưa khớp phiếu."""

from datetime import timedelta

from app import worker
from app.core import clock
from app.models import AuditLog, Payment
from tests.g2.helpers import assert_error
from tests.g2.test_payments import desk, fake, services, url, visit  # noqa: F401


def start_qr(desk, visit):  # noqa: F811
    item = visit()
    assert desk.post(url(item), json={"method": "qr"}).status_code == 201
    return item


def test_bhyt_amount_cannot_exceed_the_lines(desk, visit):  # noqa: F811
    item = visit(use_bhyt=True)
    body = {"method": "cash", "note": "Đồng chi trả", "bhyt_amount": item.fee + 1}
    response = desk.post(url(item), json=body)
    assert_error(response, "VALIDATION_ERROR")
    assert "bhyt_amount" in response.json()["details"]["fields"]
    body["bhyt_amount"] = item.fee
    assert desk.post(url(item), json=body).status_code == 201


def test_void_logs_amount_and_reason(db, desk, visit):  # noqa: F811
    item = visit()
    desk.post(url(item), json={"method": "cash"})
    body = {"reason": "Bấm nhầm"}
    assert desk.post(url(item, "payment/void"), json=body).status_code == 200
    log = db.query(AuditLog).filter_by(action="void_payment").one()
    assert log.detail == {"amount": item.fee, "reason": "Bấm nhầm"}


def test_partly_paid_qr_is_not_cancelled(db, desk, visit, fake):  # noqa: F811
    item = start_qr(desk, visit)
    fake.pay(amount=1000, status="UNDERPAID")
    response = desk.post(url(item, "payment/cancel"))
    assert_error(response, "INVALID_STATE")
    assert response.json()["details"]["amount_received"] == 1000
    (link,) = fake.links.values()
    assert link["status"] == "UNDERPAID"
    view = desk.get(url(item)).json()
    assert view["payment"]["status"] == "pending"
    assert view["amount_received"] == 1000
    assert db.query(AuditLog).filter_by(action="qr_money_received").count() == 1


def test_unfinished_link_without_money_is_cancelled(desk, visit, fake):  # noqa: F811
    item = start_qr(desk, visit)
    (link,) = fake.links.values()
    link["status"] = "PROCESSING"
    assert desk.post(url(item, "payment/cancel")).json()["payment"]["status"] == "cancelled"
    assert link["status"] == "CANCELLED"


def test_money_on_an_expired_qr_stays_visible(db, desk, an, visit, fake):  # noqa: F811
    item = start_qr(desk, visit)
    fake.pay(amount=1000, status="UNDERPAID")
    payment = db.query(Payment).one()
    payment.expires_at = clock.real_now() - timedelta(seconds=1)
    payment.checked_at = None
    db.commit()
    view = desk.get(url(item)).json()
    assert view["payment"]["status"] == "expired"
    assert view["amount_received"] == 1000
    # Thu tiền mặt thay thế vẫn còn cảnh báo; người bệnh không thấy số này.
    assert desk.post(url(item), json={"method": "cash"}).json()["amount_received"] == 1000
    assert an.get(url(item, staff=False)).json()["amount_received"] == 0


def test_money_arriving_after_cancel_is_noticed(db, desk, visit, fake):  # noqa: F811
    item = start_qr(desk, visit)
    desk.post(url(item, "payment/cancel"))
    (link,) = fake.links.values()
    link["amountPaid"] = link["amount"]
    db.query(Payment).one().checked_at = None
    db.commit()
    worker.reconcile_payments()
    view = desk.get(url(item)).json()
    assert view["payment"]["status"] == "cancelled"
    assert view["amount_received"] == link["amount"]
