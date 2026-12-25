"""Che dữ liệu nhạy cảm trước khi trả ra hoặc lưu."""


def mask_phone(phone: str | None) -> str | None:
    """0912345678 → 09xx xxx 678."""
    if not phone:
        return None
    digits = "".join(char for char in phone if char.isdigit())
    if len(digits) < 7:
        return "xxx"
    return f"{digits[:2]}xx xxx {digits[-3:]}"


def mask_bhyt(number: str | None) -> str | None:
    """DN4010123456721 → DN40xxxxxxxxx21."""
    if not number:
        return None
    compact = "".join(number.split()).upper()
    if len(compact) <= 6:
        return "x" * len(compact)
    return f"{compact[:4]}{'x' * (len(compact) - 6)}{compact[-2:]}"
