from datetime import timedelta

import pytest

from app.models import Doctor
from tests.g1.helpers import add_appointment, vn

COMPLETED = vn("2026-11-20 10:28")
GOOD = {
    "rating": 5,
    "criteria": {"chuyen_mon": 5, "thai_do": 5, "giai_thich": 4, "thoi_gian_cho": 4},
    "comment": "Bác sĩ giải thích dễ hiểu.",
}


@pytest.fixture
def visit(db, login, make_patient, make_doctor, freeze_clock):
    """Lượt khám đã xong ngày 20/11/2026; `visit.send()` gửi đánh giá."""
    freeze_clock(COMPLETED + timedelta(hours=1))
    client = login("patient")
    doctor = make_doctor(
        rating=4.5,
        rating_sum=9,
        review_count=2,
        rating_distribution={"5": 1, "4": 1, "3": 0, "2": 0, "1": 0},
    )
    appointment = add_appointment(
        db,
        make_patient(client.account),
        doctor,
        vn("2026-11-20 10:15"),
        "completed",
        completed_at=COMPLETED,
    )

    class Visit:
        path = f"/api/v1/appointments/{appointment.code}/review"

        def send(self, who=client, **changes):
            return who.post(self.path, json=GOOD | changes)

    result = Visit()
    result.appointment, result.doctor, result.client = appointment, doctor, client
    return result


def refused(answer):
    assert (answer.status_code, answer.json()["code"]) == (409, "REVIEW_NOT_ALLOWED"), answer.text
    return answer.json()["details"]["reason"]


def test_review_is_pending_and_anonymous(visit):
    answer = visit.send()
    assert answer.status_code == 201
    body = answer.json()
    assert (body["status"], body["visit_date"]) == ("pending", "2026-11-20")
    assert body["author_label"] == "Anh A., 34 tuổi"
    public = visit.client.get(f"/api/v1/doctors/{visit.doctor.id}/reviews").json()
    assert public["total"] == 0


def test_last_minute_of_day_30_accepted(visit, freeze_clock):
    freeze_clock(vn("2026-12-20 23:59"))
    assert visit.send().status_code == 201


def test_day_31_rejected(visit, freeze_clock):
    freeze_clock(vn("2026-12-21 00:00"))
    assert refused(visit.send()) == "expired"


@pytest.mark.parametrize("status", ["confirmed", "checked_in", "in_progress", "no_show"])
def test_unfinished_visit_rejected(visit, db, status):
    visit.appointment.status = status
    visit.appointment.completed_at = None
    db.commit()
    assert refused(visit.send()) == "not_completed"


def test_second_review_rejected(visit):
    visit.send()
    assert refused(visit.send(rating=1)) == "already"


def test_only_the_owner_can_review(visit, login):
    assert visit.send(login("patient")).status_code == 404
    assert visit.send(login("admin")).status_code == 403


def test_review_validation(visit):
    for changes in ({"rating": 0}, {"rating": 6}, {"comment": "a" * 501}, {"criteria": {}}):
        assert visit.send(**changes).json()["code"] == "VALIDATION_ERROR"


def test_moderation_moves_the_doctor_score(visit, login, db):
    review_id = visit.send(rating=1).json()["id"]
    admin = login("admin")
    path = f"/api/v1/admin/reviews/{review_id}"

    def moderate(status):
        answer = admin.patch(path, json={"status": status})
        assert answer.status_code == 200 and answer.json()["status"] == status
        db.expire_all()
        doctor = db.get_one(Doctor, visit.doctor.id)
        return float(doctor.rating), doctor.review_count, doctor.rating_distribution["1"]

    waiting = admin.get("/api/v1/admin/reviews").json()
    assert [item["id"] for item in waiting["items"]] == [review_id]
    assert waiting["items"][0]["doctor"]["id"] == visit.doctor.id
    assert moderate("approved") == (3.3, 3, 1)  # (9 + 1) / 3
    assert moderate("approved") == (3.3, 3, 1)  # bấm lại không cộng hai lần
    public = visit.client.get(f"/api/v1/doctors/{visit.doctor.id}").json()
    assert (public["rating"], public["criteria_avg"]["giai_thich"]) == (3.3, 4)
    assert moderate("hidden") == (4.5, 2, 0)
    assert moderate("hidden") == (4.5, 2, 0)
    assert admin.get("/api/v1/admin/reviews").json()["total"] == 0
    assert admin.get("/api/v1/admin/reviews", params={"status": "hidden"}).json()["total"] == 1
    assert admin.patch(path, json={"status": "pending"}).status_code == 400
    assert admin.patch("/api/v1/admin/reviews/x", json={"status": "hidden"}).status_code == 404


def test_hiding_the_only_review_resets_to_zero(visit, login, db):
    visit.doctor.review_count, visit.doctor.rating_sum, visit.doctor.rating = 0, 0, 0
    db.commit()
    review_id = visit.send().json()["id"]
    admin = login("admin")
    for status in ("approved", "hidden"):
        admin.patch(f"/api/v1/admin/reviews/{review_id}", json={"status": status})
    db.expire_all()
    doctor = db.get_one(Doctor, visit.doctor.id)
    assert (float(doctor.rating), doctor.review_count) == (0, 0)
