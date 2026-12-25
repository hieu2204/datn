# ruff: noqa: E501 (mẫu câu và lời thoại tiếng Việt, ngắt dòng làm khó đọc)
"""So mẫu tiếng Việt có dấu và không dấu.

Mỗi từ được đưa về dạng chuẩn "chữ + số thanh điệu" (hòa, hoà → hoa2; tử → tu3), nên kiểu
đặt dấu không ảnh hưởng. Từ trong mẫu khớp với đúng từ có dấu đó, hoặc với từ gõ không dấu.
"từ từ" không bao giờ khớp mẫu "tự tử"; "tu tu" thì khớp nhưng bị coi là khớp yếu và phải
xét thêm ngữ cảnh.
"""

import re
import unicodedata
from functools import lru_cache

_TONES = {"\u0300": "2", "\u0301": "1", "\u0303": "4", "\u0309": "3", "\u0323": "5"}
_QUALITY = {"\u0302": "^", "\u0306": "(", "\u031b": "+"}

# Viết tắt hay gặp khi nhắn tin.
_SHORT = {
    "ko": "không", "k": "không", "kh": "không", "khg": "không", "hok": "không", "hông": "không",
    "hem": "không", "kg": "không", "đc": "được", "dc": "được", "đk": "được", "j": "gì",
    "bs": "bác sĩ", "bsi": "bác sĩ", "sỹ": "sĩ", "vs": "với", "ntn": "như thế nào", "r": "rồi",
    "bn": "bao nhiêu", "bnhiu": "bao nhiêu", "nhiu": "nhiêu", "cn": "chủ nhật", "hnay": "hôm nay",
    "hqa": "hôm qua", "tmh": "tai mũi họng", "rhm": "răng hàm mặt", "xn": "xét nghiệm",
    "ck": "chồng", "vk": "vợ", "ny": "người yêu", "mik": "mình", "mk": "mình", "e": "em",
    "a": "anh", "ạk": "ạ", "bhxh": "bảo hiểm xã hội", "sđt": "số điện thoại", "sdt": "số điện thoại",
    # Phương ngữ Nam.
    "giựt": "giật", "hổng": "không", "bịnh": "bệnh", "nhứt": "nhất",
}  # fmt: skip

_WORD = re.compile(r"\d+(?:[.,]\d+)?|[^\W\d_]+|[,;:.!?\n/]")


def _canon_word(word: str) -> str:
    letters, tone = [], ""
    for char in unicodedata.normalize("NFD", word.lower().replace("đ", "d|")):
        if char in _TONES:
            tone = _TONES[char]
        else:
            letters.append(_QUALITY.get(char, char))
    return "".join(letters) + tone


def _bare_word(word: str) -> str:
    return re.sub(r"[\d^(+|]", "", word) if not word[:1].isdigit() else word


@lru_cache(maxsize=512)
def canon(text: str) -> str:
    """Chuỗi các từ chuẩn hóa, mỗi từ kèm một dấu cách; dấu câu thành "," hoặc "."."""
    out: list[str] = []
    # "9h30", "300k", "2tuổi": tách số khỏi chữ.
    for token in _WORD.findall(unicodedata.normalize("NFC", text.lower())):
        if token[0].isdigit():
            out.append(token.replace(",", "."))
        elif token in ",;:/":
            out.append(",")
        elif token in ".!?\n":
            out.append(".")
        else:
            expanded = _SHORT.get(token, token)
            # "300k", "5k" là nghìn đồng, không phải "không".
            if token == "k" and out and out[-1][0].isdigit():
                expanded = "nghìn"
            out.extend(_canon_word(word) for word in expanded.split())
    return "".join(f"{word} " for word in out)


def words(text: str) -> list[str]:
    """Các từ đã bỏ dấu, bỏ dấu câu; dùng cho tìm kiếm."""
    return words_of(canon(text).split())


def words_of(canon_words: list[str]) -> list[str]:
    return [_bare_word(word) for word in canon_words if word not in {",", "."}]


_MARKED = re.compile(r"[\^(+|]|[a-z]\d")


def is_plain(text: str) -> bool:
    """Tin gõ không dấu (hoặc gần như không): chỉ khi đó mẫu mới được khớp bản không dấu.

    Tin có dấu thì "leo" là leo, không thể là "lẹo". Câu tiếng Việt thường có trên nửa số từ
    có dấu, nên dưới 30% coi như gõ không dấu.
    """
    tokens = [word for word in canon(text).split() if word[0].isalpha()]
    return sum(bool(_MARKED.search(word)) for word in tokens) < 0.3 * len(tokens)


def has_plain_run(text: str, length: int = 4) -> bool:
    """Có một đoạn dài liên tiếp không chữ nào mang dấu, tức là đoạn đó gõ không dấu."""
    run = 0
    for token in _WORD.findall(unicodedata.normalize("NFC", text.lower())):
        run = run + 1 if token.isalpha() and token.isascii() else 0
        if run >= length:
            return True
    return False


_PATTERN_TOKEN = re.compile(r"!?[^\W\d_]+|~\d|<[^>]+>|\d+|[()|?#,.^$]|\s+")


@lru_cache(maxsize=8192)
def compile_pattern(pattern: str, plain: bool = True) -> re.Pattern[str]:
    """Mẫu là chuỗi từ tiếng Việt có dấu, cộng vài ký hiệu:

    (a|b c)  một trong các cụm      (a b)?  có hoặc không
    ~3       chen tối đa 3 từ bất kỳ, không vượt dấu câu
    #        một con số             <1[89]\\d>  số theo biểu thức chính quy
    !từ      chỉ khớp chữ có dấu, dùng khi bản không dấu trùng từ thông dụng (rơi/rồi)
    ^ $      đầu, cuối tin

    `plain`: cho phép từ trong mẫu khớp với chữ gõ không dấu.
    """
    if unknown := _PATTERN_TOKEN.sub("", pattern):
        raise ValueError(f"Mẫu có ký hiệu lạ {unknown!r}: {pattern}")
    out = [r"(?<!\S)(?:"]
    for token in _PATTERN_TOKEN.findall(pattern):
        if token.isspace():
            continue
        if token[0] == "~":
            out.append(rf"(?:[^\s,.]+ ){{0,{token[1]}}}")
        elif token == "#":
            out.append(r"\d+(?:\.\d+)? ")
        elif token == "(":
            out.append("(?:")
        elif token[0] == "<":
            out.append(f"(?:{token[1:-1]}) ")
        elif token in ")|?^$":
            out.append(token)
        elif token in ",.":
            out.append(re.escape(token) + " ")
        else:
            exact = _canon_word(token.lstrip("!"))
            forms = dict.fromkeys(
                (exact, _bare_word(exact)) if plain and token[0] != "!" else (exact,)
            )
            out.append("(?:" + "|".join(re.escape(form) for form in forms) + ") ")
    return re.compile("".join(out) + ")")


class Text:
    """Một tin nhắn đã chuẩn hóa, để so nhiều mẫu mà không chuẩn hóa lại."""

    def __init__(self, raw: str) -> None:
        self.raw = raw
        self.canon = canon(raw)
        self.plain = is_plain(raw)

    def find(self, pattern: str) -> re.Match[str] | None:
        return compile_pattern(pattern, self.plain).search(self.canon)

    def finditer(self, pattern: str) -> list[re.Match[str]]:
        return list(compile_pattern(pattern, self.plain).finditer(self.canon))

    def has(self, *patterns: str) -> bool:
        return any(self.find(pattern) for pattern in patterns)

    def part(self, value: str) -> "Text":
        """Một đoạn của `canon`, giữ nguyên cách so."""
        copy = object.__new__(Text)
        copy.raw, copy.plain, copy.canon = self.raw, self.plain, value
        return copy

    def cut(self, match: re.Match[str]) -> "Text":
        """Bản sao đã bỏ đoạn khớp."""
        return self.part(self.canon[: match.start()] + ", " + self.canon[match.end() :])
