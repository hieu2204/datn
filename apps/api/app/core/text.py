"""Chuẩn hóa chữ để tìm không dấu."""

import unicodedata


def fold(value: str) -> str:
    """Chữ thường, bỏ dấu, đ thành d, gộp khoảng trắng."""
    decomposed = unicodedata.normalize("NFD", value.lower().replace("đ", "d"))
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(stripped.split())
