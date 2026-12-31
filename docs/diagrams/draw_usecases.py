# -*- coding: utf-8 -*-
"""Sinh biểu đồ use case (svg/uc-*.svg). Chạy từ gốc dự án:
python docs/diagrams/draw_usecases.py
"""
import json
import math
import textwrap
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
NAMES = {u["id"]: u["name"] for u in json.loads((HERE / "usecases.json").read_text("utf-8"))}

LINE, FILL, BOUND, TEXT, MUTED = "#34495e", "#eef4fc", "#fbfdff", "#1b2a3a", "#4d6073"
EH = 60          # chiều cao elip
PITCH = 72       # khoảng cách hàng
TOP = 92         # tâm hàng 0
COVERED = set()


def text(x, y, value, size=14, weight="normal", fill=TEXT, style="normal", anchor="middle"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{weight}" '
            f'font-style="{style}" fill="{fill}" text-anchor="{anchor}">{escape(value)}</text>')


def ellipse(cx, cy, w, code, label):
    out = [f'<ellipse cx="{cx}" cy="{cy}" rx="{w / 2}" ry="{EH / 2}" fill="{FILL}" '
           f'stroke="{LINE}" stroke-width="1.4"/>']
    rows = textwrap.wrap(label, int(w / 8.6))
    assert len(rows) <= 2, label
    size = 14
    if code:
        y = cy - (13 if len(rows) == 2 else 8)
        out.append(text(cx, y, code, 11, "bold", MUTED))
        first = y + 15
    else:
        first = cy + 5 - (len(rows) - 1) * 8.5
    for i, row in enumerate(rows):
        out.append(text(cx, first + i * 16, row, size))
    return out


def actor(x, cy, name):
    s = f'stroke="{LINE}" stroke-width="1.8" fill="none"'
    out = [f'<circle cx="{x}" cy="{cy - 26}" r="9" {s}/>',
           f'<path d="M{x} {cy - 17}V{cy + 7}M{x - 15} {cy - 9}H{x + 15}'
           f'M{x} {cy + 7}L{x - 12} {cy + 25}M{x} {cy + 7}L{x + 12} {cy + 25}" {s}/>']
    for i, row in enumerate(textwrap.wrap(name, 10)):
        out.append(text(x, cy + 43 + i * 17, row, 14, "bold"))
    return out


def border(node, toward):
    """Điểm trên viền elip theo hướng tới `toward`."""
    cx, cy, w = node
    dx, dy = toward[0] - cx, toward[1] - cy
    k = 1 / math.hypot(dx / (w / 2), dy / (EH / 2))
    return cx + dx * k, cy + dy * k


def relation(a, b, kind, t):
    p, q = border(a, b[:2]), border(b, a[:2])
    ang = math.atan2(q[1] - p[1], q[0] - p[0])
    head = "".join(
        f"M{q[0]:.1f} {q[1]:.1f}l{-11 * math.cos(ang + d):.1f} {-11 * math.sin(ang + d):.1f}"
        for d in (0.42, -0.42))
    line = (f'<path d="M{p[0]:.1f} {p[1]:.1f}L{q[0]:.1f} {q[1]:.1f}" stroke="{LINE}" '
            f'stroke-width="1.2" stroke-dasharray="6 4" fill="none"/>'
            f'<path d="{head}" stroke="{LINE}" stroke-width="1.3" fill="none"/>')
    x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
    label = (f'<rect x="{x - 31:.1f}" y="{y - 9:.1f}" width="62" height="17" fill="#fff" opacity="0.95"/>'
             + text(x, y + 4, f"«{kind}»", 11.5, style="italic"))
    return line, label


def generalize(x, y_child, y_parent):
    """Mũi tên tam giác rỗng từ tác nhân con lên tác nhân cha (cùng cột)."""
    start, end = y_child - 38, y_parent + 52
    return [f'<path d="M{x} {start}V{end + 12}" stroke="{LINE}" stroke-width="1.3" fill="none"/>',
            f'<path d="M{x} {end}l-8 13h16z" stroke="{LINE}" stroke-width="1.3" fill="#fff"/>']


def diagram(file, title, width, cols, nodes, actors, edges=(), gens=()):
    """cols: {tên cột: (cx, rộng elip)}; nodes: {mã: (cột, hàng, nhãn)};
    actors: {tên: (x, hàng, [mã...])}; edges: (từ, đến, "include"|"extend"[, t]); gens: (con, cha)."""
    pos, rows = {}, [0]
    for key, (col, row, label) in nodes.items():
        cx, w = cols[col]
        pos[key] = (cx, TOP + row * PITCH, w)
        rows.append(row)
    rows += [a[1] for a in actors.values()]
    height = int(TOP + max(rows) * PITCH + 75)
    lefts = [cx - w / 2 for cx, w in cols.values()]
    rights = [cx + w / 2 for cx, w in cols.values()]
    x0, x1 = min(lefts) - 32, max(rights) + 22
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" font-family="Arial, sans-serif">',
           f'<rect width="{width}" height="{height}" fill="#fff"/>',
           f'<rect x="{x0}" y="12" width="{x1 - x0}" height="{height - 24}" fill="{BOUND}" '
           f'stroke="{LINE}" stroke-width="1.4"/>',
           text((x0 + x1) / 2, 40, title, 16, "bold")]
    # Đường liên kết vẽ trước để không đè chữ trong elip.
    where = {}
    for name, (x, row, keys) in actors.items():
        cy = TOP + row * PITCH
        where[name] = (x, cy)
        for key in keys:
            cx, ey, w = pos[key]
            left = x < cx
            sx = x + (24 if left else -24)
            ex = cx - w / 2 if left else cx + w / 2
            out.append(f'<path d="M{sx} {cy}L{ex} {ey}" stroke="{LINE}" stroke-width="1.2" fill="none"/>')
    labels = []
    for edge in edges:
        a, b, kind = edge[:3]
        line, label = relation(pos[a], pos[b], kind, edge[3] if len(edge) > 3 else 0.5)
        out.append(line)
        labels.append(label)
    for key, (col, row, label) in nodes.items():
        cx, cy, w = pos[key]
        code = key if key in NAMES else ""
        if code:
            COVERED.add(code)
        out += ellipse(cx, cy, w, code, label)
    out += labels
    for name, (x, row, keys) in actors.items():
        out += actor(x, where[name][1], name)
    for child, parent in gens:
        out += generalize(where[child][0], where[child][1], where[parent][1])
    out.append("</svg>")
    (HERE / "svg").mkdir(exist_ok=True)
    (HERE / "svg" / f"{file}.svg").write_text("\n".join(out), "utf-8")


def n(number):
    return "UC-%02d" % number


def table(col, items, start=0, step=1):
    return {n(k): (col, start + i * step, label) for i, (k, label) in enumerate(items)}


def codes(*numbers):
    return [n(k) for k in numbers]


TWO = {"a": (300, 240), "b": (650, 240)}
L, R = 62, 872

# 1. Tổng quát
left = ["Tra cứu bác sĩ, giá, cẩm nang", "Hỏi trợ lý AI", "Đăng ký, đăng nhập",
        "Đặt, đổi, hủy lịch khám", "Xem kết quả khám, trả phí QR", "Đánh giá sau khám",
        "Tiếp nhận, check-in, hàng đợi", "Đặt, đổi, hủy lịch hộ", "Thu phí, hồ sơ, sửa vắng nhầm"]
right = ["Khám, kê đơn, ghi kết quả", "Quản lý bác sĩ, lịch làm việc", "Quản lý tài khoản, bảng giá",
         "Duyệt đánh giá, duyệt nối hồ sơ", "Kho tri thức, cài đặt, nhật ký", "Xem tổng quan, doanh thu",
         "Nhắc lịch, tính vắng mặt, gửi thư", "Đối soát thanh toán QR", "Trả lời AI, đăng nhập Google, thư"]
nodes = {f"l{i}": ("a", i, v) for i, v in enumerate(left)}
nodes |= {f"r{i}": ("b", i, v) for i, v in enumerate(right)}
diagram("uc-01-tong-quat", "Hệ thống đặt lịch khám An Tâm", 940, TWO, nodes, {
    "Khách": (L, 1, ["l0", "l1", "l2"]),
    "Bệnh nhân": (L, 4, ["l3", "l4", "l5"]),
    "Lễ tân": (L, 7, ["l6", "l7", "l8"]),
    "Bác sĩ": (R, 0, ["r0"]),
    "Quản trị viên": (R, 3, ["r1", "r2", "r3", "r4", "r5"]),
    "Tiến trình nền": (R, 6, ["r6", "r7"]),
    "Hệ thống ngoài": (R, 8, ["r7", "r8"]),
}, gens=[("Bệnh nhân", "Khách")])

# 2. Tài khoản và đăng nhập
nodes = table("a", [(7, "Đăng ký bằng email"), (8, "Đăng nhập bằng mật khẩu"), (9, "Đăng nhập bằng OTP"),
                    (10, "Đăng nhập, đăng ký Google"), (22, "Sửa thông tin, mật khẩu"),
                    (23, "Đồng ý dùng Claude, tải dữ liệu"), (58, "Xóa tài khoản"), (24, "Đăng xuất"),
                    (25, "Đăng nhập nhân viên"), (48, "Đổi mật khẩu nhân viên")])
nodes[n(11)] = ("b", 1, "Quên và đặt lại mật khẩu")
diagram("uc-02-tai-khoan", "Tài khoản và đăng nhập", 940, TWO, nodes, {
    "Khách": (L, 1.5, codes(7, 8, 9, 10)),
    "Bệnh nhân": (L, 5, codes(22, 23, 58, 24)),
    "Nhân viên": (L, 8, codes(24, 25, 48)),
    "Google": (R, 3, codes(10)),
}, edges=[(n(11), n(8), "extend")])

# 3. Tra cứu công khai
ONE = {"a": (440, 300)}
nodes = table("a", [(1, "Xem thông tin bệnh viện"), (2, "Xem chuyên khoa"), (3, "Tìm và lọc bác sĩ"),
                    (4, "Xem hồ sơ, giờ trống, đánh giá"), (5, "Xem bảng giá"), (6, "Đọc cẩm nang, hướng dẫn")])
diagram("uc-03-tra-cuu", "Tra cứu công khai", 720, ONE, nodes, {
    "Khách": (110, 1.2, codes(1, 2, 3, 4, 5, 6)),
    "Bệnh nhân": (110, 4, []),
}, gens=[("Bệnh nhân", "Khách")])

# 4. Đặt lịch và quản lý lịch hẹn
nodes = {n(19): ("a", 0, "Quản lý hồ sơ người khám"), n(14): ("a", 1, "Đặt lịch 4 bước"),
         n(17): ("a", 2.6, "Đổi lịch"), n(18): ("a", 3.6, "Hủy lịch"), n(21): ("a", 4.7, "Xem thông báo"),
         n(16): ("a", 6, "Xem lịch hẹn")}
nodes |= {n(81): ("b", 0.3, "Kiểm tra dấu hiệu cấp cứu"), n(79): ("b", 1.5, "Giữ chỗ"),
          n(80): ("b", 3.4, "Gửi thư và thông báo"), n(55): ("b", 5, "Thêm vào lịch điện thoại"),
          n(56): ("b", 6, "Bật báo giờ sớm hơn"), n(57): ("b", 7, "Xem số người chờ trước")}
diagram("uc-04-dat-lich", "Đặt lịch và quản lý lịch hẹn", 940, TWO, nodes, {
    "Bệnh nhân": (L, 2.5, codes(14, 19, 17, 18, 21, 16)),
    "Máy chủ thư": (R, 3, codes(80)),
}, edges=[(n(81), n(14), "extend"), (n(14), n(79), "include"), (n(14), n(80), "include", 0.3),
          (n(17), n(79), "include", 0.72), (n(17), n(80), "include", 0.6), (n(18), n(80), "include", 0.42),
          (n(55), n(16), "extend"), (n(56), n(16), "extend"), (n(57), n(16), "extend")])

# 5. Sau khám
nodes = table("a", [(53, "Xem kết quả khám, đơn thuốc"), (54, "Xem phiếu thu, trả phí QR"),
                    (20, "Đánh giá sau khám")], 0, 1.2)
nodes |= {n(76): ("b", 1.2, "Đối soát thanh toán QR"), n(40): ("b", 2.4, "Duyệt đánh giá")}
diagram("uc-05-sau-kham", "Sau khám: kết quả, phí, đánh giá", 940, TWO, nodes, {
    "Bệnh nhân": (L, 1.2, codes(53, 54, 20)),
    "payOS": (R, 0.8, codes(76)),
    "Quản trị viên": (R, 2.4, codes(40)),
}, edges=[(n(54), n(76), "include")])

# 6. Lễ tân: tiếp nhận và điều phối
THREE = {"a": (240, 210), "b": (550, 210), "c": (850, 210)}
nodes = table("a", [(26, "Danh sách tiếp nhận"), (27, "Check-in bằng mã"), (28, "Hàng đợi, gọi vào"),
                    (31, "Xem lịch các bác sĩ"), (29, "Đặt lịch hộ"), (67, "Xử lý lịch cần xử lý"),
                    (30, "Tra cứu bệnh nhân")])
nodes |= {n(29): ("a", 4, "Đặt lịch hộ"), n(67): ("a", 5.5, "Xử lý lịch cần xử lý"),
          n(30): ("a", 7.1, "Tra cứu bệnh nhân"), n(66): ("b", 5, "Đổi lịch hộ"), n(49): ("b", 6.1, "Hủy lịch hộ"),
          n(68): ("b", 7.3, "Xem số điện thoại đầy đủ"), n(80): ("c", 4, "Gửi thư và thông báo")}
diagram("uc-06-le-tan-tiep-nhan", "Lễ tân: tiếp nhận và điều phối", 990, THREE, nodes, {
    "Lễ tân": (L, 3, codes(26, 27, 28, 31, 29, 67, 30)),
}, edges=[(n(66), n(67), "extend"), (n(49), n(67), "extend", 0.55), (n(68), n(30), "extend"),
          (n(29), n(80), "include", 0.45), (n(66), n(80), "include", 0.5), (n(49), n(80), "include", 0.5)])

# 7. Lễ tân: thu phí, hồ sơ, vắng mặt
nodes = {n(59): ("a", 0.5, "Thu phí khám"), n(26): ("a", 2.5, "Danh sách tiếp nhận"),
         n(30): ("a", 5, "Tra cứu bệnh nhân")}
nodes |= table("b", [(60, "Hủy phiếu tiền mặt"), (76, "Đối soát thanh toán QR"),
                     (64, "Đưa về Đã đến"), (65, "Gỡ lần vắng tính nhầm"),
                     (61, "Sửa hồ sơ tại quầy"), (62, "Gửi yêu cầu nối hồ sơ"), (63, "Gỡ hồ sơ nối nhầm")])
nodes[n(72)] = ("b", 8.2, "Duyệt nối hồ sơ")
diagram("uc-07-le-tan-quay", "Lễ tân: thu phí, hồ sơ, vắng mặt", 880, {"a": (260, 220), "b": (590, 220)}, nodes, {
    "Lễ tân": (L, 2.8, codes(59, 26, 30)),
    "payOS": (818, 1, codes(76)),
    "Quản trị viên": (818, 8.2, codes(72)),
}, edges=[(n(60), n(59), "extend"), (n(59), n(76), "include"), (n(64), n(26), "extend"),
          (n(65), n(26), "extend"), (n(61), n(30), "extend"), (n(62), n(30), "extend"),
          (n(63), n(30), "extend")])

# 8. Bác sĩ
nodes = {n(32): ("a", 0, "Xem lịch hôm nay, lịch tuần"), n(33): ("a", 2, "Gọi vào, ghi chú, hoàn thành"),
         n(34): ("a", 3.6, "Xem một lịch theo mã"), n(69): ("b", 1, "Ghi dịch vụ đã làm"),
         n(70): ("b", 2, "Ghi kết quả, đơn thuốc"), n(71): ("b", 3, "Xem lịch sử khám")}
diagram("uc-08-bac-si", "Bác sĩ khám bệnh", 940, TWO, nodes, {
    "Bác sĩ": (L, 1.4, codes(32, 33, 34)),
    "Lễ tân": (L, 3.6, codes(34)),
}, edges=[(n(69), n(33), "extend"), (n(70), n(33), "extend", 0.45), (n(71), n(33), "extend")])

# 9. Quản trị: bác sĩ và lịch làm việc
nodes = table("a", [(74, "Thêm bác sĩ"), (75, "Quản lý chuyên khoa"), (36, "Sửa hồ sơ bác sĩ"),
                    (37, "Sửa ca làm việc"), (38, "Thêm, xóa ngày nghỉ"), (39, "Quản lý ngày lễ")])
nodes |= {n(78): ("b", 3.5, "Đánh dấu lịch bị ảnh hưởng"), n(80): ("b", 5.3, "Gửi thư và thông báo")}
diagram("uc-09-quan-tri-lich", "Quản trị: bác sĩ và lịch làm việc", 940, TWO, nodes, {
    "Quản trị viên": (L, 2.5, codes(74, 75, 36, 37, 38, 39)),
    "Tiến trình nền": (R, 2, codes(78)),
}, edges=[(n(78), n(36), "extend"), (n(37), n(78), "include"), (n(38), n(78), "include", 0.45),
          (n(39), n(78), "include"), (n(78), n(80), "include")])

# 10. Quản trị: nội dung, tài khoản, hệ thống
nodes = table("a", [(35, "Xem tổng quan"), (50, "Quản lý tài khoản"), (51, "Quản lý bảng giá"),
                    (40, "Duyệt đánh giá"), (72, "Duyệt nối hồ sơ"), (41, "Quản lý kho tri thức AI"),
                    (42, "Xem nhật ký trợ lý AI"), (43, "Cài đặt, trạng thái thư"), (52, "Xem nhật ký thao tác")])
nodes[n(73)] = ("b", 0, "Xem doanh thu")
diagram("uc-10-quan-tri-he-thong", "Quản trị: nội dung, tài khoản, hệ thống", 800, TWO, nodes, {
    "Quản trị viên": (L, 4, codes(35, 50, 51, 40, 72, 41, 42, 43, 52)),
}, edges=[(n(73), n(35), "extend")])

# 11. Trợ lý AI
nodes = {n(12): ("a", 0, "Hỏi trợ lý AI"), n(15): ("a", 2, "Đặt lịch qua trợ lý AI"),
         n(13): ("a", 3.3, "Xem lại, xóa trò chuyện"), n(81): ("b", 1, "Kiểm tra dấu hiệu cấp cứu"),
         n(79): ("b", 2.4, "Giữ chỗ")}
diagram("uc-11-tro-ly-ai", "Trợ lý AI", 940, TWO, nodes, {
    "Khách": (L, 0.5, codes(12, 13)),
    "Bệnh nhân": (L, 2.6, codes(15)),
    "Claude API": (R, 0, codes(12)),
}, edges=[(n(15), n(12), "extend"), (n(12), n(81), "include"), (n(15), n(81), "include", 0.45),
          (n(15), n(79), "include")], gens=[("Bệnh nhân", "Khách")])

# 12. Tiến trình nền
nodes = table("a", [(44, "Tính vắng mặt, khóa đặt lịch"), (45, "Nhắc trước 24 giờ, 2 giờ"),
                    (46, "Xử lý thư chờ, thử lại"), (76, "Đối soát thanh toán QR"),
                    (77, "Báo giờ khám sớm hơn"), (47, "Xóa dữ liệu quá hạn")])
nodes[n(78)] = ("b", 0.5, "Đánh dấu lịch bị ảnh hưởng")
diagram("uc-12-tien-trinh-nen", "Tiến trình nền", 940, TWO, nodes, {
    "Tiến trình nền": (L, 2.5, codes(44, 45, 46, 76, 77, 47)),
    "Máy chủ thư": (R, 2, codes(46)),
    "payOS": (R, 3.5, codes(76)),
}, edges=[(n(78), n(44), "extend"), (n(78), n(45), "extend")])

missing = sorted(set(NAMES) - COVERED)
assert not missing, f"Use case chưa có trong biểu đồ chi tiết: {missing}"
print("Da sinh 12 bieu do use case")
