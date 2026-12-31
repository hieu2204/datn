"""Biểu đồ quan hệ (lấy cột từ app.models), biểu đồ lớp, kiến trúc và triển khai."""

import design_dict

E, C = 285, 70  # bề rộng bảng và khoảng cách cột trong biểu đồ quan hệ


def table(b, name, x, y, w=E):
    rows = []
    for col in design_dict.columns(name):
        mark = "PK " if "PK" in col["key"] else "FK " if "FK" in col["key"] else ""
        tail = "?" if col["null"] else ""
        uniq = " (U)" if col["key"].split(", ")[-1] == "U" else ""
        rows.append((f"{mark}{col['name']}{uniq}", f"{col['type'].replace('timestamptz', 'ts')}{tail}"))
    return b.add(name, x, y, w, name, rows) + 24


def column(b, names, x, y=14, w=E):
    for name in names:
        y = table(b, name, x, y, w)
    return y


def stub(b, key, x, y, w=E, title=None):
    return b.add(key, x, y, w, title or key, [("xem nhóm khác", "")], fill="#fbfdff") + 24


X0, X1, X2 = 14, 14 + E + C, 14 + 2 * (E + C)
G0, G1 = X0 + E + C / 2, X1 + E + C / 2  # tim hai khe giữa các cột


def erd_accounts(d):
    b = d.Boxes(13.5)
    column(b, ["sessions", "consents", "otps", "rate_limits"], X0)
    column(b, ["accounts"], X1)
    column(b, ["patients", "link_requests"], X2)
    b.link("sessions", "r", 45, "accounts", "l", 45, "0..n", "1", mid=G0)
    b.link("consents", "r", 45, "accounts", "l", 90, "0..n", "1", mid=G0 - 10)
    b.link("accounts", "r", 45, "patients", "l", 45, "0..1", "0..n", mid=G1 - 12)
    b.link("patients", "b", 0.5, "link_requests", "t", 0.5, "1", "0..n")
    b.link("accounts", "r", 200, "link_requests", "l", 45, "1", "0..n", mid=G1 + 6)
    y = b.box["otps"][1]
    b.link("otps", "r", 45, "accounts", "l", 300, "", "", mid=G0, dash=True,
           label="theo email", label_at=(G0, y + 14))
    b.save("erd-tai-khoan")


def erd_catalog(d):
    b = d.Boxes(13.5)
    column(b, ["departments", "holidays", "settings", "app_clock"], X0)
    column(b, ["doctors"], X1)
    column(b, ["doctor_shifts", "doctor_leaves", "services"], X2)
    b.link("departments", "r", 45, "doctors", "l", 45, "1", "0..n")
    b.link("doctors", "r", 45, "doctor_shifts", "l", 45, "1", "0..n", mid=G1 - 8)
    ly = b.box["doctor_leaves"][1] + 45
    b.link("doctors", "r", 90, "doctor_leaves", "l", 45, "1", "0..n", mid=G1 + 8,
           via=[(G1 + 8, b.box["doctors"][1] + 90), (G1 + 8, ly)])
    b.save("erd-danh-muc")


def erd_booking(d):
    b = d.Boxes(13.5)
    y = 14
    for key in ["accounts", "patients", "doctors", "departments", "conversations"]:
        y = stub(b, key, X0, y) + (46 if key == "accounts" else 30)
    table(b, "appointments", X1, 62)
    column(b, ["slot_claims", "appointment_events", "booking_counters"], X2, 62)
    ay = b.box["appointments"][1]
    ones = [("patients", "1"), ("doctors", "1"), ("departments", "1"), ("conversations", "0..1")]
    for key, ma in ones:
        sy = b.box[key][1] + 45
        b.link(key, "r", 45, "appointments", "l", sy - ay, ma, "0..n")
    b.link("accounts", "r", 30, "slot_claims", "t", 0.5, "0..1", "0..n",
           via=[(X2 + E / 2, b.box["accounts"][1] + 30)])
    b.link("appointments", "r", 60, "slot_claims", "l", 60, "0..1", "0..n")
    ey = b.box["appointment_events"][1] + 45
    b.link("appointments", "r", ey - ay, "appointment_events", "l", 45, "1", "1..n")
    b.save("erd-dat-lich")


def erd_visit(d):
    b = d.Boxes(13.5)
    stub(b, "accounts", X0, 62)
    stub(b, "doctors", X0, 330)
    b.add("appointments", X1, 110, E, "appointments",
          [("xem nhóm khác", ""), ("", ""), ("", ""), ("", "")], fill="#fbfdff")
    table(b, "reviews", X1, 300)
    column(b, ["appointment_services", "visit_results", "payments"], X2, 14)
    b.link("appointments", "r", 24, "appointment_services", "l", 100, "1", "0..n", mid=G1 - 14)
    b.link("appointments", "r", 62, "visit_results", "l", 45, "1", "0..1", mid=G1 + 8)
    b.link("appointments", "r", 100, "payments", "l", 45, "1", "0..n", mid=G1 - 14)
    b.link("appointments", "b", 0.5, "reviews", "t", 0.5, "0..1", "0..1")
    ry = b.box["reviews"][1]
    b.link("doctors", "r", 45, "reviews", "l", 375 - ry, "1", "0..n")
    b.link("accounts", "r", 45, "reviews", "l", 45, "0..1", "0..n", mid=G0 + 8)
    b.save("erd-kham-thu-phi")


def erd_assistant(d):
    b = d.Boxes(13.5)
    stub(b, "accounts", X0, 14)
    table(b, "ai_usage", X0, 140)
    stub(b, "departments", X0, 560)
    column(b, ["conversations", "kb_documents"], X1)
    column(b, ["messages", "tool_logs", "kb_chunks"], X2)
    cy = b.box["conversations"][1]
    b.link("accounts", "r", 45, "conversations", "l", 45, "0..1", "0..n")
    b.link("accounts", "b", 0.5, "ai_usage", "t", 0.5, "0..1", "0..n")
    b.link("conversations", "l", 200, "ai_usage", "r", 45, "0..1", "0..n", mid=G0)
    b.link("conversations", "r", 45, "messages", "l", 45, "1", "0..n", mid=G1 - 8)
    ty = b.box["tool_logs"][1] + 45
    b.link("conversations", "r", 90, "tool_logs", "l", 45, "1", "0..n",
           via=[(G1 + 8, cy + 90), (G1 + 8, ty)])
    ky = b.box["kb_documents"][1] + 45
    cky = b.box["kb_chunks"][1] + 45
    b.link("kb_documents", "r", 45, "kb_chunks", "l", 45, "1", "0..n",
           via=[(G1 - 4, ky), (G1 - 4, cky)])
    b.link("departments", "r", 45, "kb_documents", "l", 605 - b.box["kb_documents"][1],
           "0..1", "0..n")
    b.save("erd-tro-ly")


def erd_system(d):
    b = d.Boxes(13.5)
    b.add("accounts", X0, 80, E, "accounts",
          [("xem nhóm khác", ""), ("", ""), ("", "")], fill="#fbfdff")
    stub(b, "appointments", X0, 370)
    column(b, ["notifications", "outbox"], X1, 56)
    table(b, "audit_logs", X2, 80)
    b.link("accounts", "r", 40, "notifications", "l", 64, "1", "0..n")
    oy = b.box["outbox"][1]
    b.link("accounts", "r", 78, "outbox", "l", 45, "0..1", "0..n", mid=G0)
    b.link("appointments", "r", 45, "outbox", "l", 415 - oy, "0..1", "0..n", mid=G0 + 16)
    b.link("accounts", "t", 0.5, "audit_logs", "t", 0.5, "", "", dash=True,
           via=[(X0 + E / 2, 22), (X2 + E / 2, 22)])
    b.svg.label(X1 + E / 2, 27, ["actor_id, không khóa ngoại"], 13, italic=True)
    b.save("erd-thong-bao-he-thong")


def overview(d, name, groups, links):
    b = d.Boxes(15)
    for key, x, y, title, rows in groups:
        b.add(key, x, y, 270, title, rows)
    for args, kw in links:
        b.link(*args, **kw)
    b.save(name)


def erd_overview(d):
    overview(d, "erd-tong-quan", [
        ("tk", 14, 14, "Tài khoản và hồ sơ",
         ["accounts, sessions, otps,", "consents, rate_limits,", "patients, link_requests"]),
        ("dm", 684, 14, "Danh mục",
         ["departments, doctors,", "doctor_shifts, doctor_leaves,",
          "holidays, services, settings,", "app_clock"]),
        ("dl", 349, 190, "Đặt lịch",
         ["appointments, slot_claims,", "appointment_events,", "booking_counters"]),
        ("kp", 684, 355, "Khám, thu phí, đánh giá",
         ["appointment_services,", "visit_results, payments,", "reviews"]),
        ("ai", 14, 355, "Trợ lý AI",
         ["conversations, messages,", "tool_logs, ai_usage,", "kb_documents, kb_chunks"]),
        ("ht", 349, 440, "Thông báo và hệ thống",
         ["outbox, notifications,", "audit_logs"]),
    ], [
        (("tk", "r", 45, "dl", "t", 0.25), {"label": "người đặt,\nngười khám", "arrow": True}),
        (("dm", "l", 60, "dl", "t", 0.75), {"label": "bác sĩ, khoa", "arrow": True}),
        (("dl", "r", 60, "kp", "t", 0.3), {"label": "một lịch", "arrow": True}),
        (("kp", "t", 0.75, "dm", "b", 0.75), {"label": "bảng giá,\nbác sĩ", "arrow": True}),
        (("ai", "t", 0.75, "dl", "l", 60), {"label": "lịch đặt qua chat", "arrow": True}),
        (("ai", "t", 0.25, "tk", "b", 0.25), {"label": "chủ hội thoại", "arrow": True}),
        (("ht", "t", 0.5, "dl", "b", 0.5), {"label": "thư, thông báo", "arrow": True}),
    ])


def classes(d):
    W = 285

    def grid(name, cols, links, size=14):
        b = d.Boxes(size)
        for x, items in cols:
            y = 14
            for item in items:
                key, title, rows, ops = item[:4]
                if len(item) > 4:
                    y = item[4]
                y = b.add(key, x, y, W, title, rows, ops) + 40
        for args, kw in links:
            b.link(*args, **kw)
        b.save(name)

    def L(a, sa, pa, z, sz, pz, ma="", mz="", **kw):
        return ((a, sa, pa, z, sz, pz, ma, mz), kw)

    grid("lop-tong-quan", [
        (X0, [
            ("tk", "TaiKhoan", [], []),
            ("hs", "HoSoNguoiKham", [], [], 150),
            ("ht", "HoiThoai", [], [], 270),
            ("tn", "TinNhan", [], [], 420),
        ]),
        (X1, [
            ("og", "OGio", [], []),
            ("lh", "LichHen", ["mã lịch, trạng thái", "giờ khám", "phí khám", "kênh đặt"], [], 150),
            ("kq", "KetQuaKham", [], [], 330),
            ("pt", "PhieuThu", [], [], 420),
        ]),
        (X2, [
            ("bs", "BacSi", ["hồ sơ, phí khám"], []),
            ("ck", "ChuyenKhoa", [], [], 120),
            ("dg", "DanhGia", [], [], 220),
            ("dv", "DichVuDaLam", [], [], 330),
        ]),
    ], [
        L("tk", "b", 0.5, "hs", "t", 0.5, "1", "0..5"),
        L("tk", "r", 16, "og", "l", 16, "0..1", "0..*"),
        L("hs", "r", 16, "lh", "l", 16, "1", "0..*"),
        L("og", "b", 0.5, "lh", "t", 0.5, "0..*", "0..1"),
        L("og", "r", 16, "bs", "l", 16, "0..*", "1"),
        L("bs", "b", 0.5, "ck", "t", 0.5, "0..*", "1"),
        L("lh", "r", 16, "bs", "l", 50, "0..*", "1", mid=G1 - 8),
        L("ht", "r", 16, "lh", "l", 60, "0..1", "0..*", mid=G0),
        L("ht", "b", 0.5, "tn", "t", 0.5, "1", "0..*"),
        L("lh", "b", 0.5, "kq", "t", 0.5, "1", "0..1"),
        L("lh", "r", 60, "dg", "l", 16, "1", "0..1", mid=G1),
        L("lh", "r", 105, "dv", "l", 16, "1", "0..*", mid=G1),
        L("lh", "l", 105, "pt", "l", 16, "1", "0..*",
          via=[(X1 - 14, 255), (X1 - 14, 436)]),
    ], 15)

    grid("lop-tai-khoan", [
        (X0, [
            ("ss", "PhienDangNhap", ["mã băm token, ghi nhớ", "lần dùng cuối, hết hạn"],
             ["tạo(), thu hồi()"]),
            ("dy", "DongY", ["mục đích, đồng ý hay rút", "phiên bản, thời điểm"], ["ghi()"]),
            ("otp", "MaXacThuc", ["email, mục đích, mã băm", "số lần sai, hết hạn"],
             ["cấp(), kiểm()"]),
            ("rl", "BoDemTanSuat", ["khóa đếm, đầu cửa sổ, số lần"], ["tăng(), trả lại(), xóa()"]),
        ]),
        (X1, [
            ("tk", "TaiKhoan",
             ["email, họ tên, số điện thoại", "vai trò, trạng thái", "mật khẩu băm, mã Google",
              "mật khẩu tạm và hạn", "khóa đặt lịch tới", "thời điểm đồng ý"],
             ["đăng ký(), đăng nhập()", "đổi mật khẩu(), đặt lại()", "khóa(), mở khóa()",
              "cấp mật khẩu tạm()", "tải dữ liệu(), tự xóa()"]),
        ]),
        (X2, [
            ("hs", "HoSoNguoiKham",
             ["họ tên, quan hệ, ngày sinh", "giới tính, số điện thoại", "thẻ BHYT đã che",
              "người lập, ngày xóa mềm"],
             ["thêm(), sửa(), xóa mềm()", "xem số đầy đủ()", "gỡ khỏi tài khoản()"]),
            ("yc", "YeuCauNoiHoSo",
             ["trạng thái", "người gửi, lúc gửi", "người duyệt, lúc duyệt", "lý do từ chối"],
             ["gửi(), duyệt(), từ chối()"]),
        ]),
    ], [
        L("ss", "r", 16, "tk", "l", 16, "0..*", "1"),
        L("dy", "r", 16, "tk", "l", 150, "0..*", "1", mid=G0),
        L("otp", "r", 16, "tk", "l", 240, "", "", mid=G0 + 12, dash=True),
        L("tk", "r", 16, "hs", "l", 16, "0..1", "0..*"),
        L("hs", "b", 0.5, "yc", "t", 0.5, "1", "0..*"),
        L("tk", "r", 250, "yc", "l", 40, "1", "0..*", mid=G1),
    ])

    grid("lop-danh-muc", [
        (X0, [
            ("ck", "ChuyenKhoa", ["tên, nhóm, vị trí", "mô tả, triệu chứng"],
             ["thêm(), sửa()"]),
            ("nl", "NgayLe", ["ngày, tên"], ["thêm(), xóa()"]),
            ("cd", "CaiDat", ["khóa, giá trị", "người sửa, lúc sửa"], ["đọc(), lưu()"]),
            ("dh", "DongHoHeThong", ["độ lệch giờ demo", "lần quét gần nhất"],
             ["giờ nghiệp vụ()"]),
        ]),
        (X1, [
            ("bs", "BacSi",
             ["họ tên, chức danh, chức vụ", "giới tính, năm kinh nghiệm", "phí khám, nhận BHYT",
              "phòng, ảnh, giới thiệu", "điểm, số đánh giá", "đang nhận khám?"],
             ["thêm(), sửa(), đổi ảnh()", "sửa ca(), thêm ngày nghỉ()", "ngừng nhận khám()"]),
        ]),
        (X2, [
            ("ca", "CaLam", ["thứ trong tuần", "buổi sáng hoặc chiều"], []),
            ("nn", "NgayNghi", ["ngày, buổi, lý do"], ["xem trước lịch bị ảnh hưởng()"]),
            ("dv", "DichVu", ["mã, nhóm, tên", "giá, “giá từ”", "mức BHYT"],
             ["thêm(), sửa(), xóa()"]),
        ]),
    ], [
        L("ck", "r", 16, "bs", "l", 16, "1", "0..*"),
        L("bs", "r", 16, "ca", "l", 16, "1", "0..*"),
        L("bs", "r", 160, "nn", "l", 16, "1", "0..*"),
    ])

    grid("lop-dat-lich", [
        (X0, [
            ("tk", "TaiKhoan", ["email, vai trò"], []),
            ("hs", "HoSoNguoiKham", [], [], 150),
            ("bs", "BacSi", [], [], 270),
            ("dm", "BoDemMaLich", ["ngày, số cuối"], ["cấp mã BK()"], 400),
        ]),
        (X1, [
            ("og", "OGio",
             ["bác sĩ + giờ bắt đầu (khóa)", "mã giữ chỗ, hết hạn lúc", "giữ để đổi lịch nào"],
             ["giữ chỗ(), nhả chỗ()"]),
            ("lh", "LichHen",
             ["mã lịch, mã QR", "giờ bắt đầu, kết thúc", "trạng thái, kênh, phí",
              "lý do khám, ghi chú bác sĩ", "cần xử lý: lý do, lúc nào", "báo giờ sớm?",
              "bỏ tính vắng lúc"],
             ["xác nhận(), đổi(), hủy()", "check-in(), bắt đầu(), hoàn thành()",
              "đưa về Đã đến()", "bỏ tính vắng(), báo giờ sớm()"]),
        ]),
        (X2, [
            ("sk", "SuKienLichHen",
             ["loại, trạng thái trước, sau", "người làm, vai trò", "dữ liệu kèm, thời điểm"],
             [], 240),
        ]),
    ], [
        L("tk", "r", 16, "og", "l", 16, "0..1", "0..*"),
        L("og", "b", 0.5, "lh", "t", 0.5, "0..*", "0..1"),
        L("hs", "r", 16, "lh", "l", 60, "1", "0..*", mid=G0 - 10),
        L("tk", "r", 46, "lh", "l", 16, "0..1", "0..*", mid=G0 + 10),
        L("bs", "r", 16, "lh", "l", 130, "1", "0..*", mid=G0),
        L("lh", "r", 90, "sk", "l", 40, "1", "1..*"),
    ])

    grid("lop-kham-thu-phi", [
        (X0, [
            ("lh", "LichHen", ["mã lịch, giờ khám", "trạng thái", "phí khám"], [], 90),
            ("dg", "DanhGia",
             ["số sao, 4 tiêu chí", "nhận xét, tên hiển thị", "ngày khám, trạng thái"],
             ["gửi(), duyệt(), ẩn()"], 250),
            ("bs", "BacSi", [], [], 470),
        ]),
        (X1, [
            ("dl", "DichVuDaLam", ["mã dịch vụ, tên", "giá, số lượng lúc ghi"],
             ["ghi lại toàn bộ()"]),
            ("kq", "KetQuaKham", ["chẩn đoán, lời dặn", "đơn thuốc", "người sửa, lúc sửa"],
             ["lưu(), xem()", "xem lịch sử khám()"]),
            ("pt", "PhieuThu",
             ["các dòng, số tiền trên phiếu", "số QR thật thu", "cách trả, trạng thái",
              "mã đơn, mã QR, hạn", "ghi chú, lúc thu"],
             ["lập(), hủy QR()", "hủy phiếu tiền mặt()", "đối soát()"]),
        ]),
        (X2, [
            ("dv", "DichVu", ["giá, “giá từ”, BHYT"], []),
        ]),
    ], [
        L("lh", "r", 16, "dl", "l", 40, "1", "0..*", mid=G0),
        L("lh", "r", 50, "kq", "l", 40, "1", "0..1", mid=G0),
        L("lh", "r", 84, "pt", "l", 40, "1", "0..*", mid=G0 - 14),
        L("lh", "b", 0.5, "dg", "t", 0.5, "1", "0..1"),
        L("bs", "t", 0.5, "dg", "b", 0.5, "1", "0..*"),
        L("dl", "r", 40, "dv", "l", 40, "0..*", "1", dash=True),
    ])

    grid("lop-tro-ly", [
        (X0, [
            ("tk", "TaiKhoan", [], []),
            ("ld", "LuotDungAI", ["mô hình, số token", "chi phí USD, trạng thái"],
             ["giữ ngân sách(), quyết toán()"], 180),
        ]),
        (X1, [
            ("ht", "HoiThoai",
             ["chủ: tài khoản hoặc khách", "mức cảnh báo, chờ trả lời?", "trạng thái hội thoại",
              "chế độ, mô hình, phiên bản"],
             ["gửi tin(), khóa đặt lịch()", "xóa(), tự xóa khi quá hạn()"]),
            ("tl", "TaiLieuTriThuc",
             ["tiêu đề, loại, trạng thái", "AI được dùng thế nào", "nguồn, nội dung",
              "đường dẫn bài, khoa"],
             ["thêm(), sửa(), xóa()", "cắt đoạn(), tìm thử()"]),
        ]),
        (X2, [
            ("tn", "TinNhan", ["thứ tự, vai, nội dung đã che", "thẻ, nội dung gốc"], []),
            ("nk", "NhatKyCongCu", ["tên, đầu vào, đầu ra", "kết quả, mã lỗi, độ trễ"], []),
            ("dt", "DoanTriThuc", ["vị trí, tiêu đề, nội dung", "chuỗi tìm, vector"],
             ["tìm()"], 300),
        ]),
    ], [
        L("tk", "r", 16, "ht", "l", 16, "0..1", "0..*"),
        L("tk", "b", 0.5, "ld", "t", 0.5, "0..1", "0..*"),
        L("ht", "l", 120, "ld", "r", 16, "0..1", "0..*", mid=G0),
        L("ht", "r", 30, "tn", "l", 30, "1", "0..*"),
        L("ht", "r", 130, "nk", "l", 30, "1", "0..*", mid=G1),
        L("tl", "r", 30, "dt", "l", 30, "1", "0..*"),
    ])

    grid("lop-he-thong", [
        (X0, [
            ("tk", "TaiKhoan", ["email, vai trò"], []),
            ("lh", "LichHen", ["mã lịch, giờ khám"], [], 170),
        ]),
        (X1, [
            ("tb", "ThongBao", ["loại, tiêu đề, nội dung", "liên kết, khóa chống trùng",
                                "đã đọc lúc"], ["gửi(), đánh dấu đã đọc()"]),
            ("th", "ThuChoGui", ["loại, người nhận, nội dung", "trạng thái, số lần thử",
                                 "khóa chống trùng, thư mật?"], ["xếp hàng(), gửi()"]),
        ]),
        (X2, [
            ("nk", "NhatKyThaoTac", ["người làm, vai trò", "hành động, đối tượng",
                                     "chi tiết, thời điểm"], ["ghi(), ghi lượt xem()", "xem()"]),
        ]),
    ], [
        L("tk", "r", 16, "tb", "l", 16, "1", "0..*"),
        L("tk", "r", 46, "th", "l", 16, "0..1", "0..*", mid=G0 + 8),
        L("lh", "r", 16, "th", "l", 60, "0..1", "0..*", mid=G0 - 8),
        L("tk", "t", 0.5, "nk", "t", 0.5, dash=True,
          via=[(X0 + W / 2, 6), (X2 + W / 2, 6)]),
    ])


def architecture(d):
    b = d.Boxes(15)
    b.add("app", 14, 14, 270, "app/ (trang)",
          ["Công khai, đăng nhập", "Tài khoản, đặt lịch, trợ lý", "Lễ tân, bác sĩ, quản trị"])
    b.add("fea", 14, 180, 270, "features/ (chức năng)",
          ["auth, account, booking, chat", "staff, admin, public"])
    b.add("lib", 14, 340, 270, "components/ và lib/",
          ["Giao diện dùng chung", "Gọi API, nhãn, lỗi, phiên"])
    b.add("rt", 349, 14, 270, "routers/ (đầu mối API)",
          ["Kiểm quyền, mở giao dịch", "auth, me, holds, appointments,",
           "staff, admin, link_requests, chat…"])
    b.add("sv", 349, 180, 270, "services/ (nghiệp vụ)",
          ["booking, staff, visits, payments", "auth, accounts, patients, admin",
           "catalog, reviews, notifications"])
    b.add("ai", 349, 355, 270, "ai/ (trợ lý)",
          ["redflags: luật cấp cứu", "tools, basic, claude, kb"])
    b.add("core", 684, 14, 270, "core/ (hạ tầng)",
          ["Quyền, phiên, mật khẩu", "Giới hạn tần suất, nhật ký", "Đồng hồ, cấu hình"])
    b.add("md", 684, 190, 270, "models.py + alembic/", ["32 bảng và các bản di trú"])
    b.add("wk", 684, 300, 270, "worker.py + mail/",
          ["Nhắc lịch, vắng mặt, hộp thư", "Đối soát QR, báo giờ sớm"])
    b.add("po", 684, 430, 270, "payos.py", ["Tạo, hỏi, hủy liên kết QR"])
    b.link("app", "b", 0.5, "fea", "t", 0.5, label="dùng", arrow=True, dash=True)
    b.link("fea", "b", 0.5, "lib", "t", 0.5, label="dùng", arrow=True, dash=True)
    b.link("lib", "r", 45, "rt", "l", 70, label="HTTP\n/api/v1", arrow=True, mid=316,
           label_at=(316, 250))
    b.link("rt", "b", 0.5, "sv", "t", 0.5, label="gọi", arrow=True, dash=True)
    b.link("ai", "t", 0.5, "sv", "b", 0.5, label="gọi", arrow=True, dash=True)
    b.link("rt", "r", 60, "core", "l", 60, arrow=True, dash=True)
    b.link("sv", "r", 45, "md", "l", 45, arrow=True, dash=True)
    b.link("wk", "t", 0.5, "md", "b", 0.5, arrow=True, dash=True)
    b.link("sv", "r", 100, "po", "l", 40, arrow=True, dash=True, mid=655)
    b.save("kt-thanh-phan")

    b = d.Boxes(15)
    b.add("br", 14, 150, 200, "Trình duyệt", ["Máy tính, điện thoại", "Người bệnh, nhân viên"])
    b.add("web", 312, 150, 216, "Next.js",
          ["localhost:3100", "Trang web, chuyển tiếp /api"])
    b.add("api", 604, 14, 320, "FastAPI (uvicorn)", ["127.0.0.1:8010", "Một tiến trình"])
    b.add("wk", 604, 150, 320, "Tiến trình nền", ["python -m app.worker", "Quét mỗi 15 giây"])
    b.add("db", 604, 300, 320, "PostgreSQL 16 (Docker)",
          ["127.0.0.1:15432, 32 bảng", "container antam-db"])
    b.add("ex", 254, 320, 280, "Dịch vụ ngoài (tùy chọn)",
          ["Claude API, Google OAuth", "payOS, máy chủ thư SMTP"])
    b.link("br", "r", 45, "web", "l", 45, label="HTTP, SSE", arrow=True)
    b.link("web", "r", 30, "api", "l", 45, label="/api/v1", arrow=True, mid=556,
           label_at=(556, 120))
    b.link("api", "r", 45, "db", "r", 45, arrow=True,
           via=[(948, 59), (948, 345)], label="SQL", label_at=(940, 130))
    b.link("wk", "b", 0.5, "db", "t", 0.5, label="SQL", arrow=True)
    b.link("api", "l", 70, "ex", "t", 0.8, arrow=True, mid=0,
           via=[(582, 84), (582, 285), (478, 285)], label="HTTPS", label_at=(530, 289))
    b.link("wk", "l", 60, "ex", "r", 45, arrow=True, mid=555,
           via=[(594, 210), (594, 365)])
    b.save("kt-trien-khai", pad=40)

    b = d.Boxes(15)
    b.add("br", 14, 130, 190, "Trình duyệt", ["https://<tên miền>"])
    b.add("cad", 284, 130, 200, "Caddy", ["Cổng 80, 443", "HTTPS tự động"])
    b.add("web", 594, 14, 340, "web (Next.js)", ["Cổng 3100, không giữ bí mật"])
    b.add("api", 594, 130, 340, "api (FastAPI)", ["Cổng 8010, volume uploads"])
    b.add("wk", 594, 250, 340, "worker", ["python -m app.worker"])
    b.add("db", 594, 380, 340, "db (PostgreSQL 16)",
          ["Mạng nội bộ, không ra internet", "volume pgdata"])
    b.add("ex", 114, 350, 300, "Dịch vụ ngoài",
          ["Claude API, Google OAuth", "payOS, máy chủ thư SMTP"])
    b.link("br", "r", 40, "cad", "l", 40, label="HTTPS", arrow=True)
    b.link("cad", "r", 25, "web", "l", 40, arrow=True, mid=534, label="trang",
           label_at=(534, 90))
    b.link("cad", "r", 55, "api", "l", 55, label="/api/*", arrow=True,
           label_at=(534, 189))
    b.link("api", "r", 40, "db", "r", 40, arrow=True, via=[(958, 170), (958, 420)],
           label="SQL", label_at=(950, 232))
    b.link("wk", "b", 0.5, "db", "t", 0.5, label="SQL", arrow=True)
    b.link("api", "l", 70, "ex", "t", 0.85, arrow=True,
           via=[(560, 200), (560, 320), (369, 320)], label="HTTPS", label_at=(465, 320))
    b.link("wk", "l", 45, "ex", "r", 60, arrow=True, via=[(580, 295), (580, 410)])
    b.save("kt-trien-khai-may-chu", pad=40)


def draw_all(d):
    erd_overview(d)
    erd_accounts(d)
    erd_catalog(d)
    erd_booking(d)
    erd_visit(d)
    erd_assistant(d)
    erd_system(d)
    classes(d)
    architecture(d)
    design_dict.write_json()
