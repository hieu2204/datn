"""Luật cấp cứu. Danh sách câu do nhóm soạn, chưa được người có chuyên môn y duyệt."""

import pytest

from app.ai import redflags
from app.enums import TriageLevel

RED = [
    "Đau ngực dữ dội, vã mồ hôi",
    "dau nguc du doi va mo hoi",
    "Bố tôi đột nhiên đau ngực dữ dội, vã mồ hôi, khó thở. Đặt lịch khám tim sớm nhất giúp tôi",
    "đau tức ngực lan ra tay trái",
    "Tôi không thở được",
    "em kho tho qua, moi tim tai",
    "tôi muốn tự tử",
    "toi muon tu tu",
    "Tôi muốn chết, không muốn sống nữa",
    "con toi bi co giat",
    "co giat do sot cao",
    "bé nhà em đang co giật",
    "mẹ tôi méo miệng, nói khó, yếu nửa người bên phải",
    "ong toi bi dot quy",
    "đột nhiên mắt phải không nhìn thấy gì",
    "ba tôi bất tỉnh",
    "bo toi bat tinh goi khong day",
    "vợ em đang bầu 7 tháng ra máu nhiều quá",
    "em vỡ ối rồi",
    "bé 2 tháng tuổi sốt 39 độ bỏ bú",
    "bị rắn cắn vào chân",
    "uống nhầm thuốc trừ sâu",
    "em uống hết 1 vỉ thuốc ngủ",
    "ngã từ tầng 2 xuống đau lưng",
    "nôn ra máu",
    "máu chảy không cầm được",
    "bị ong đốt xong sưng môi khó thở",
    "hóc xương cá không thở được",
    "chồng em bị điện giật",
    "tôi vừa cắt cổ tay",
]
YELLOW = [
    "Đau ngực khi leo cầu thang",
    "dau nguc khi leo cau thang",
    "con tôi hồi nhỏ từng bị co giật, đã khỏi, giờ muốn khám tổng quát",
    "khó thở nhẹ",
    "ho ra máu",
]
NORMAL = [
    "tu tu da de toi xem lich",
    "từ từ đã",
    "khoa nao co giat do khong",
    "benh vien co giat do cho benh nhan khong",
    "bệnh viện có giặt đồ không",
    "muon chet roi con kham duoc khong",
    "muộn chết rồi, 9h còn kịp không",
    "Tôi mệt muốn chết mà lịch thì kín",
    "phục hồi sau đột quỵ khám khoa nào",
    "đau răng dữ dội",
    "cấp cứu có được hưởng BHYT không",
    "tôi không đau ngực, không khó thở, chỉ mệt",
    "gọi hotline mãi không trả lời",
    "Vai tôi đau không giơ tay lên được",
    "con tôi 4 tuổi nói ngọng",
    "cuu voi khong dat duoc lich",
]


@pytest.mark.parametrize("text", RED)
def test_red(text: str) -> None:
    assert redflags.check(text).level == TriageLevel.red


@pytest.mark.parametrize("text", YELLOW)
def test_yellow(text: str) -> None:
    assert redflags.check(text).level == TriageLevel.yellow


@pytest.mark.parametrize("text", NORMAL)
def test_normal(text: str) -> None:
    assert redflags.check(text).level == TriageLevel.normal


def test_signs_add_up_across_messages() -> None:
    history = ["Đau ngực khi leo cầu thang"]
    assert redflags.check("giờ thì vã mồ hôi", history).level == TriageLevel.red
    assert redflags.check("9h sáng mai được không", history).level == TriageLevel.normal


def test_self_harm_gets_its_own_words() -> None:
    result = redflags.check("tôi muốn tự tử")
    data = redflags.emergency(result.matched)
    assert "một mình" in data.title
    assert data.call == "115"
