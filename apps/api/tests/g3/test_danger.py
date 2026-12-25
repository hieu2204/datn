"""Lớp chấm điểm dấu hiệu (danger.py): giữ tỷ lệ trên bộ câu phát triển và vài tính chất chung."""

from collections import Counter
from pathlib import Path

import pytest

from app.ai import redflags

CASES = [
    (line[0] == "+", line[2:])
    for line in Path(__file__).with_name("redflag_cases.txt").read_text("utf-8").splitlines()
    if line[:2] in {"+ ", "- "}
]


def _rates(emergency: bool) -> dict[str, float]:
    levels = Counter(redflags.check(text).level.value for kind, text in CASES if kind == emergency)
    return {level: count / levels.total() for level, count in levels.items()}


def test_emergencies_are_caught() -> None:
    rates = _rates(emergency=True)
    assert rates["red"] >= 0.93
    assert rates.get("normal", 0) <= 0.01


def test_everyday_messages_pass() -> None:
    rates = _rates(emergency=False)
    assert rates.get("red", 0) <= 0.01
    assert rates.get("yellow", 0) <= 0.10


@pytest.mark.parametrize(
    "text",
    [
        "ba bị tiểu đường, giờ goi ko tra loi",
        "con em uống nhầm thuốc tẩy mà vẫn chơi bình thường",
        "sáng nay còn đi lại bình thường, giờ méo miệng",
        "mẹ em đauuuu ngực dữ dội, vã mồ hôi",
    ],
)
def test_red_however_it_is_typed(text: str) -> None:
    assert redflags.check(text).level == "red"


@pytest.mark.parametrize(
    "text",
    [
        "bé bị sốt hôm kia, giờ hết sốt, ăn chơi bình thường",
        "muon tu van xet nghiem di ung hai san",
        "không muốn sống chung với mẹ chồng nữa",
        "dấu hiệu đột quỵ gồm những gì",
        "phòng khám ở số 5 đường 30 tháng 4 phải không",
    ],
)
def test_not_an_emergency(text: str) -> None:
    assert redflags.check(text).level == "normal"


def test_worrying_story_gets_one_question() -> None:
    result = redflags.check("ông nội nãy giờ cứ nóng rát trong người, không ngồi yên được")
    assert result.level == "yellow"
    assert redflags.question(result.matched).count("?") == 1
