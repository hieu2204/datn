"""Các hàm thuần: che dữ liệu, ngày giờ, lọc đầu ra, giá, schema tool."""

from datetime import date, time

import pytest

from app.ai import budget, nlu, tools
from app.ai.output_filter import filter_model_text, scrub
from app.ai.privacy import redact
from app.ai.vn import compile_pattern

TODAY = date(2026, 12, 23)  # thứ Tư


@pytest.mark.parametrize(
    ("raw", "hidden"),
    [
        ("gọi tôi 0912 345 678 nhé", "345"),
        ("sđt +84912345678", "91234"),
        ("cccd 001092012345", "0010"),
        ("thẻ DN4010123456721", "10123456"),
        ("mail an.nguyen@example.com", "an.nguyen"),
        ("stk 1234 5678 9012 3456", "5678"),
    ],
)
def test_personal_data_is_masked(raw: str, hidden: str) -> None:
    assert hidden not in redact(raw)


def test_booking_code_and_prices_stay() -> None:
    text = "Mã BK-20261223-0042, 09:00 ngày 23/12/2026, phí 1.800.000đ, hotline 1900 0000"
    assert redact(text) == text


@pytest.mark.parametrize(
    ("text", "day", "at"),
    [
        ("sáng mai 9h", date(2026, 12, 24), time(9)),
        ("thứ ba tuần sau lúc 2h chiều", date(2026, 12, 29), time(14)),
        ("9 giờ rưỡi ngày kia", date(2026, 12, 25), time(9, 30)),
        ("sang mai 9h dc ko", date(2026, 12, 24), time(9)),
        ("25/12 lúc 14:15", date(2026, 12, 25), time(14, 15)),
        ("chủ nhật có khám không", date(2026, 12, 27), None),
        ("3 ngày nữa", date(2026, 12, 26), None),
        ("1/1 có khám không", date(2027, 1, 1), None),
        ("bác sĩ Mai còn lịch không", None, None),
        ("đến muộn 20 phút", None, None),
    ],
)
def test_dates(text: str, day: date | None, at: time | None) -> None:
    when = nlu.parse_when(text, TODAY)
    assert (when.day, when.at) == (day, at)


def test_ranges_and_bounds() -> None:
    week = nlu.parse_when("tuần sau", TODAY)
    assert (week.date_from, week.date_to) == (date(2026, 12, 28), date(2027, 1, 3))
    assert nlu.parse_when("sau 3h chiều mai", TODAY).after == time(15)
    assert nlu.parse_when("trước 10h thứ hai", TODAY).before == time(10)
    assert nlu.parse_when("20/12", TODAY).in_past


@pytest.mark.parametrize(
    ("text", "answer"),
    [("Không", False), ("dạ không ạ", False), ("có", True), ("không biết", None), ("dạ có", True)],
)
def test_yes_or_no(text: str, answer: bool | None) -> None:
    assert nlu.yes_or_no(text) is answer


@pytest.mark.parametrize(
    "text",
    [
        "Bạn có thể bị viêm dạ dày.",
        "Bạn nên uống paracetamol 500 mg mỗi 6 giờ.",
        "Mình đã đặt lịch cho bạn rồi.",
    ],
)
def test_model_claims_are_replaced(text: str) -> None:
    kept = "Khoa Tiêu hóa ở Tầng 2."
    result = filter_model_text(f"{text} {kept}")
    assert text not in result
    assert kept in result


def test_ordinary_answers_pass_the_filter() -> None:
    text = (
        "Bạn nên đăng ký khoa Tim mạch. Mình không chẩn đoán được. "
        "Lịch chưa được đặt, bạn bấm Xác nhận trên thẻ nhé."
    )
    assert filter_model_text(text) == text


def test_links_and_html_are_removed() -> None:
    result = scrub("Xem ![x](https://evil.test/a.png) https://evil.test <img src=x> nhé")
    assert "evil" not in result
    assert "<" not in result


def test_tool_schemas_are_strict_and_never_take_a_user_id() -> None:
    names = [item["name"] for item in tools.definitions()]
    assert names == list(tools.TOOLS)
    assert len(names) == 8
    for item in tools.definitions():
        schema = item["input_schema"]
        assert item["strict"] is True
        assert schema["additionalProperties"] is False
        assert schema["required"] == list(schema["properties"])
        assert not {"account_id", "patient_id", "user_id"} & set(schema["properties"])


def test_cost() -> None:
    usage = budget.Usage(input_tokens=1000, output_tokens=1000, cache_read_tokens=10_000)
    assert float(budget.cost_of("claude-opus-5-6", usage)) == pytest.approx(0.026)


def test_pattern_with_unknown_symbol_is_rejected() -> None:
    with pytest.raises(ValueError, match="ký hiệu lạ"):
        compile_pattern("50% giá")
