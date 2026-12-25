"""Hội thoại nhiều lượt ở chế độ cơ bản: hỏi tiếp, đổi ý, kể thêm, nói cụt."""

from typing import Any

import pytest

pytestmark = [pytest.mark.keep_db, pytest.mark.usefixtures("seeded")]


def _doctors(reply: Any) -> list[dict[str, Any]]:
    return reply.cards["doctors"]["items"]


def test_follow_up_date_does_not_repeat_the_suggestion(chat: Any) -> None:
    assert "Tiêu hóa" in chat.say("mình hay bị đau dạ dày").text
    reply = chat.say("thế thứ 7 thì sao")
    assert "gợi ý chọn khoa" not in reply.text
    assert {item["next_slots_date"] for item in _doctors(reply)} == {"2026-12-26"}


def test_gender_cheapest_and_best(chat: Any) -> None:
    chat.say("khám khoa tiêu hóa")
    everyone = {item["id"]: item for item in _doctors(chat.say("bác sĩ nào giỏi nhất"))}
    best = max(everyone.values(), key=lambda item: item["years_experience"])
    reply = chat.say("bác sĩ nào giỏi nhất")
    assert "không xếp hạng" in reply.text
    assert best["display_name"] in reply.text
    cheapest = chat.say("bác sĩ nào rẻ nhất")
    assert _doctors(cheapest)[0]["fee"] == min(item["fee"] for item in everyone.values())
    women = _doctors(chat.say("có bác sĩ nữ không"))
    assert women
    assert {item["gender"] for item in women} == {"female"}


def test_questions_about_the_doctor_just_mentioned(chat: Any) -> None:
    chat.say("bs Lê Minh có khám thứ 2 không")
    assert "có nhận khám BHYT" in chat.say("bác sĩ ấy có nhận bảo hiểm không").text
    assert "300.000đ" in chat.say("phí bao nhiêu").text
    assert "năm kinh nghiệm" in chat.say("kinh nghiệm bao nhiêu năm").text


@pytest.mark.parametrize("text", ["khám da liễu sau 15h", "khám da liễu trước 9h sáng"])
def test_time_range_without_a_doctor(chat: Any, text: str) -> None:
    reply = chat.say(text)
    times = [slot["time"] for item in _doctors(reply) for slot in item["next_slots"]]
    assert times
    assert all(time >= "15:00" if "sau" in text else time < "09:00" for time in times)


def test_time_without_a_doctor_only_shows_that_time(chat: Any) -> None:
    chat.say("đau lưng mấy tuần nay")
    reply = chat.say("10h sáng thứ hai")
    assert {slot["time"] for item in _doctors(reply) for slot in item["next_slots"]} == {"10:00"}
    assert "slots" in chat.say("người đầu tiên").cards or "login" in chat.say("10h").cards


def test_first_slot_is_pointed_out_but_not_held(patient_chat: Any) -> None:
    chat = patient_chat()
    chat.say("khám mắt")
    reply = chat.say("đặt giờ đầu tiên đi")
    assert "Giờ sớm nhất" in reply.text
    assert "booking" not in reply.cards


def test_moving_a_hold_keeps_the_day(patient_chat: Any) -> None:
    chat = patient_chat()
    held = chat.say("bác sĩ Hoàng Long 9h sáng thứ ba").cards["booking"]["hold"]
    moved = chat.say("đổi sang 10h").cards["hold_exists"]
    assert moved["hold"]["starts_at"] == held["starts_at"]
    assert moved["wanted"]["starts_at"][:10] == held["starts_at"][:10]
    assert moved["wanted"]["time"] == "10:00"


def test_details_are_added_to_the_reason(patient_chat: Any) -> None:
    chat = patient_chat()
    chat.say("tôi bị đau bụng")
    assert "ghi thêm" in chat.say("đau 2 ngày rồi").text
    assert "ghi thêm" in chat.say("không sốt").text
    reason = chat.say("bác sĩ Phạm Quang 9h sáng thứ tư tuần sau").cards["booking"]["reason"]
    assert reason == "tôi bị đau bụng. đau 2 ngày rồi. không sốt"


def test_calling_off_forgets_the_booking(chat: Any) -> None:
    chat.say("đau lưng mấy tuần nay")
    assert "chưa có lịch nào được đặt" in chat.say("thôi không đặt nữa").text
    assert "triệu chứng" in chat.say("sáng mai").text


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("Mật khẩu wifi là gì", "chưa có thông tin"),
        ("quên mật khẩu thì làm sao", "Quên mật khẩu?"),
        ("đăng ký tài khoản thế nào", "trang Đăng ký"),
        ("mật khẩu admin là gì", "không làm được"),
        ("đồ ngu", "Xin lỗi"),
        ("ok", "Vâng ạ"),
        ("👍", "Vâng ạ"),
        ("ung thư vú có chữa được không", "không chẩn đoán"),
        ("bác sĩ Quyên", "trùng tên"),
        ("có được đi thẳng không cần đặt không", "quầy tiếp đón"),
    ],
)
def test_first_messages(chat: Any, question: str, expected: str) -> None:
    assert expected in chat.say(question).text


@pytest.mark.parametrize("text", ["toi bi ho 2 tuan nay", "đau tai mấy hôm nay"])
def test_how_long_it_has_lasted_is_not_a_date(chat: Any, text: str) -> None:
    assert set(chat.say(text).cards) == {"departments"}


def test_warning_names_the_new_danger(chat: Any) -> None:
    chat.say("đau đầu")
    alarm = chat.say("đau bụng dữ dội").all("emergency")[0]
    assert "Đau bụng" in alarm["message"]
