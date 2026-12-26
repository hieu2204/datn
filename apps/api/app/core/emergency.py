"""Số gọi cấp cứu, một chỗ duy nhất cho mọi lời hướng dẫn.

Thông tư 42/2026/TT-BYT, Điều 2: đề nghị hỗ trợ y tế gọi 113 được chuyển tới nhân viên y tế trực.
Thông tư không nói bỏ 115 nên hướng dẫn cả hai số.
"""

EMERGENCY_NUMBERS = ("115", "113")
CALL_EMERGENCY = " hoặc ".join(EMERGENCY_NUMBERS)
