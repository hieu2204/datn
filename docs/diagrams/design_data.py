"""Nội dung các biểu đồ hoạt động, trình tự, trạng thái. Được gọi từ draw_design.py."""

import design_structure


def activities(d):
    d.activity(
        "hd-dang-nhap", ["Người dùng", "Hệ thống"],
        [
            ("s", 0, 0, "s", ""),
            ("open", 0, 1, "a", "Mở trang đăng nhập đúng vai trò"),
            ("type", 0, 2, "a", "Nhập email và mật khẩu"),
            ("count", 1, 2, "a", "Đếm lượt thử theo email và địa chỉ IP"),
            ("over", 1, 3, "d", "Vượt giới hạn thử?"),
            ("wait", 0, 3, "a", "Đọc thời gian phải chờ"),
            ("ok", 1, 4, "d", "Đúng mật khẩu, đúng cửa, tài khoản dùng được?"),
            ("err", 0, 4, "a", "Đọc lỗi chung, thử lại hoặc chọn Quên mật khẩu"),
            ("sess", 1, 5, "a", "Trả lại lượt đếm, tạo phiên; nhân viên thì ghi nhật ký"),
            ("temp", 1, 6, "d", "Đang dùng mật khẩu tạm?"),
            ("new", 0, 6, "a", "Đặt mật khẩu mới"),
            ("home", 1, 7, "a", "Mở trang làm việc của vai trò"),
            ("e", 1, 8, "e", ""),
        ],
        [
            ("s", "open"), ("open", "type"), ("type", "count"), ("count", "over"),
            ("over", "wait", "Có"), ("over", "ok", "Không"), ("ok", "err", "Không"),
            ("err", "type", None, "gl"), ("ok", "sess", "Có"), ("sess", "temp"),
            ("temp", "new", "Có"), ("temp", "home", "Không"), ("new", "home", None, "vh"),
            ("home", "e"),
        ],
    )

    d.activity(
        "hd-tiep-nhan-kham", ["Lễ tân", "Hệ thống", "Bác sĩ"],
        [
            ("s", 0, 0, "s", ""),
            ("in", 0, 1, "a", "Nhập mã lịch, đọc mã QR hoặc tìm theo tên"),
            ("ok", 1, 2, "d", "Đúng ngày, chưa quá 30 phút?"),
            ("no", 0, 2, "a", "Báo lý do; lịch đã bị tính vắng thì xử lý đánh vắng nhầm"),
            ("e0", 0, 3, "e", ""),
            ("queue", 1, 4, "a", "Chuyển “Đã đến”, đưa vào hàng đợi"),
            ("call", 2, 4, "a", "Mời vào khám (lễ tân cũng mời được)"),
            ("busy", 1, 5, "d", "Bác sĩ đang khám người khác?"),
            ("run", 1, 6, "a", "Chuyển “Đang khám”"),
            ("note", 2, 6, "a", "Đọc lý do khám, xem lần khám trước, ghi chú"),
            ("res", 2, 7, "a", "Ghi kết quả, đơn thuốc, dịch vụ đã làm"),
            ("done", 2, 8, "a", "Bấm Hoàn thành"),
            ("fin", 1, 8, "a", "Chuyển “Đã khám”, mời đánh giá, báo có kết quả"),
            ("pay", 0, 8, "a", "Lập phiếu thu (xem quy trình thu phí)"),
            ("e", 0, 9, "e", ""),
        ],
        [
            ("s", "in"), ("in", "ok", None, "hv"), ("ok", "no", "Sai"), ("no", "e0"),
            ("ok", "queue", "Đạt"), ("queue", "call"), ("call", "busy"),
            ("busy", "queue", "Có, chờ", "gl"),
            ("busy", "run", "Không"), ("run", "note"), ("note", "res"), ("res", "done"),
            ("done", "fin"), ("fin", "pay"), ("pay", "e"),
        ],
    )

    d.activity(
        "hd-bac-si-nghi", ["Quản trị viên", "Hệ thống", "Người bệnh hoặc lễ tân"],
        [
            ("s", 0, 0, "s", ""),
            ("add", 0, 1, "a", "Thêm ngày nghỉ, ngày lễ, bỏ ca hoặc ngừng nhận khám"),
            ("has", 1, 2, "d", "Còn lịch bị ảnh hưởng?"),
            ("save0", 2, 2, "a", "Không cần làm gì thêm"),
            ("e0", 2, 3, "e", ""),
            ("list", 1, 3, "a", "Hiện danh sách lịch bị ảnh hưởng"),
            ("sure", 0, 4, "d", "Vẫn lưu?"),
            ("e1", 0, 5, "e", ""),
            ("mark", 1, 5, "a", "Lưu, đánh dấu “cần xử lý”, gửi thư và thông báo"),
            ("who", 2, 6, "a", "Người bệnh đổi hoặc hủy, không xét hạn giờ, số lần đổi; lễ tân cũng đổi hộ, hủy hộ được ở trang Cần xử lý"),
            ("clear", 1, 9, "a", "Cập nhật lịch, gỡ dấu, báo người có tài khoản"),
            ("e", 1, 10, "e", ""),
        ],
        [
            ("s", "add"), ("add", "has", None, "hv"), ("has", "save0", "Không"), ("save0", "e0"),
            ("has", "list", "Có"), ("list", "sure", None, "hv"), ("sure", "e1", "Không"),
            ("sure", "mark", "Có"), ("mark", "who", None, "hv"), ("who", "clear", None, "vh"),
            ("clear", "e"),
        ],
    )

    d.activity(
        "hd-thu-phi", ["Lễ tân", "Hệ thống", "Người bệnh, payOS"],
        [
            ("s", 0, 0, "s", ""),
            ("open", 0, 1, "a", "Mở trang Thu phí, chọn lịch “Đã khám”"),
            ("calc", 1, 2, "a", "Tính phiếu: phí khám và dịch vụ bác sĩ đã ghi"),
            ("set", 0, 3, "a", "Nhập giá dịch vụ “giá từ”; lịch BHYT nhập tiền phải trả và ghi chú"),
            ("how", 1, 4, "d", "Trả bằng cách nào?"),
            ("cash", 0, 4, "a", "Nhận tiền mặt, bấm Đã thu"),
            ("qr", 1, 5, "a", "Lưu phiếu chờ, xin mã QR từ payOS (hạn 15 phút)"),
            ("scan", 2, 5, "a", "Quét mã, chuyển khoản"),
            ("ask", 1, 6, "a", "Hỏi payOS trạng thái (web và tiến trình nền)"),
            ("st", 1, 7, "d", "Đã trả đủ tiền?"),
            ("exp", 1, 8, "d", "Mã hết hạn hoặc bị hủy?"),
            ("new", 1, 9, "a", "Lập lại phiếu nếu cần"),
            ("e1", 1, 10, "e", ""),
            ("paid", 1, 11, "a", "Ghi “Đã thu”, báo người bệnh"),
            ("view", 2, 11, "a", "Xem phiếu thu trong chi tiết lịch"),
            ("e", 2, 12, "e", ""),
        ],
        [
            ("s", "open"), ("open", "calc"), ("calc", "set"), ("set", "how", None, "hv"),
            ("how", "cash", "Tiền mặt"), ("how", "qr", "QR"), ("qr", "scan"),
            ("scan", "ask", None, "vh"), ("ask", "st"), ("st", "exp", "Chưa"),
            ("exp", "new", "Có"), ("new", "e1"), ("exp", "ask", "Chưa", "gr"),
            ("st", "paid", "Đủ", "gl"), ("cash", "paid", None, "gl"),
            ("paid", "view"), ("view", "e"),
        ],
    )

    d.activity(
        "hd-huy-phieu", ["Lễ tân", "Hệ thống"],
        [
            ("s", 0, 0, "s", ""),
            ("open", 0, 1, "a", "Mở phiếu đã thu nhầm, bấm Hủy phiếu"),
            ("why", 0, 2, "a", "Nhập lý do (3 đến 300 ký tự)"),
            ("ok", 1, 3, "d", "Phiếu tiền mặt, đã thu trong hôm nay?"),
            ("no", 0, 3, "a", "Đọc lỗi: không hủy được"),
            ("e0", 0, 4, "e", ""),
            ("void", 1, 5, "a", "Chuyển phiếu sang “Đã hủy”, ghi lý do và nhật ký, báo người bệnh"),
            ("again", 0, 6, "a", "Lập lại phiếu đúng nếu cần"),
            ("rev", 1, 6, "a", "Doanh thu bỏ phiếu đã hủy, liệt kê riêng"),
            ("e", 0, 7, "e", ""),
        ],
        [
            ("s", "open"), ("open", "why"), ("why", "ok", None, "hv"), ("ok", "no", "Không"),
            ("no", "e0"), ("ok", "void", "Có"), ("void", "rev"), ("rev", "again"), ("again", "e"),
        ],
    )

    d.activity(
        "hd-noi-ho-so", ["Lễ tân", "Hệ thống", "Quản trị viên"],
        [
            ("s", 0, 0, "s", ""),
            ("find", 0, 1, "a", "Tìm hồ sơ lập tại quầy, xem giấy tờ người bệnh"),
            ("mail", 0, 2, "a", "Nhập email tài khoản, đối chiếu họ tên chủ tài khoản"),
            ("ok", 1, 3, "d", "Nối được và chưa có yêu cầu chờ?"),
            ("no", 0, 3, "a", "Đọc lỗi, kiểm lại email hoặc hồ sơ"),
            ("e0", 0, 4, "e", ""),
            ("req", 1, 5, "a", "Lưu yêu cầu “Chờ duyệt”, ghi nhật ký"),
            ("see", 2, 5, "a", "Mở trang Nối hồ sơ, đối chiếu hai bên"),
            ("dec", 2, 6, "d", "Duyệt?"),
            ("rej", 2, 7, "a", "Từ chối, ghi lý do"),
            ("e1", 2, 8, "e", ""),
            ("do", 1, 9, "a", "Gắn hồ sơ và lịch vào tài khoản, báo người bệnh"),
            ("view", 0, 9, "a", "Nối nhầm thì gỡ được ở hồ sơ"),
            ("e", 1, 10, "e", ""),
        ],
        [
            ("s", "find"), ("find", "mail"), ("mail", "ok", None, "hv"), ("ok", "no", "Không"),
            ("no", "e0"), ("ok", "req", "Được"), ("req", "see"), ("see", "dec"),
            ("dec", "rej", "Không"), ("rej", "e1"), ("dec", "do", "Có", "gl"),
            ("do", "view"), ("do", "e"),
        ],
    )

    d.activity(
        "hd-danh-vang-nham", ["Lễ tân", "Hệ thống"],
        [
            ("s", 0, 0, "s", ""),
            ("see", 0, 1, "a", "Mở lịch “Vắng mặt” bị tính nhầm"),
            ("here", 0, 2, "d", "Người bệnh có mặt, đúng ngày hẹn?"),
            ("arr", 0, 3, "a", "Bấm Người bệnh đã đến, ghi lý do"),
            ("in", 1, 3, "a", "Chuyển lịch thành “Đã đến”, ghi sự kiện và nhật ký"),
            ("ex", 0, 4, "a", "Bấm Không tính lần vắng, ghi lý do (chỉ khi chưa bỏ tính)"),
            ("mark", 1, 4, "a", "Giữ “Vắng mặt”, ghi thời điểm bỏ tính và nhật ký"),
            ("lock", 1, 5, "d", "Đang khóa đặt lịch mà không còn đủ số lần vắng?"),
            ("free", 0, 5, "a", "Mở khóa đặt lịch, báo người bệnh"),
            ("e", 1, 6, "e", ""),
        ],
        [
            ("s", "see"), ("see", "here"), ("here", "arr", "Có"), ("here", "ex", "Không", "gl"),
            ("arr", "in"), ("ex", "mark"), ("in", "lock", None, "gr"), ("mark", "lock"),
            ("lock", "free", "Có"), ("lock", "e", "Không"), ("free", "e", None, "vh"),
        ],
    )

    d.activity(
        "hd-ket-qua-kham", ["Bác sĩ", "Hệ thống", "Người bệnh"],
        [
            ("s", 0, 0, "s", ""),
            ("open", 0, 1, "a", "Mở ca đang khám hoặc vừa khám xong"),
            ("ok", 1, 2, "d", "Đang khám, hoặc xong chưa quá 24 giờ?"),
            ("no", 1, 3, "a", "Chỉ xem, không sửa được"),
            ("e0", 1, 4, "e", ""),
            ("edit", 0, 5, "a", "Nhập chẩn đoán, lời dặn, đơn thuốc; bấm Lưu"),
            ("empty", 1, 6, "d", "Bỏ trống hết?"),
            ("del", 0, 6, "a", "Kết quả cũ (nếu có) bị xóa"),
            ("e1", 0, 7, "e", ""),
            ("save", 1, 8, "a", "Lưu kết quả, ghi nhật ký"),
            ("done", 1, 9, "d", "Lịch đã “Đã khám”?"),
            ("fin", 0, 9, "a", "Bấm Hoàn thành khi khám xong"),
            ("tell", 1, 10, "a", "Báo một lần: đã có kết quả khám"),
            ("view", 2, 11, "a", "Mở lịch, xem kết quả và đơn thuốc"),
            ("e", 2, 12, "e", ""),
        ],
        [
            ("s", "open"), ("open", "ok", None, "hv"), ("ok", "no", "Không"), ("no", "e0"),
            ("ok", "edit", "Có"), ("edit", "empty"), ("empty", "del", "Có"),
            ("del", "e1"), ("empty", "save", "Không"), ("save", "done"), ("done", "fin", "Chưa"),
            ("done", "tell", "Rồi"), ("fin", "tell", None, "vh"), ("tell", "view"), ("view", "e"),
        ],
    )


def sequences(d):
    d.sequence(
        "tt-dang-ky",
        [("Khách", True), ("Web", False), ("Dịch vụ tài khoản", False), ("CSDL", False),
         ("Hộp thư đi", False)],
        [
            ("m", 0, 1, "1. Nhập thông tin, tick đồng ý điều khoản và dữ liệu sức khỏe"),
            ("m", 1, 2, "2. POST /auth/register"),
            ("m", 2, 3, "3. Đếm theo email và IP, tạo mã OTP đã băm"),
            ("alt", [
                ("email mới hoặc đang chờ xác thực", [
                    ("m", 2, 3, "4. Lưu tài khoản chờ xác thực"),
                    ("m", 2, 4, "5. Thư chứa mã 6 số"),
                ]),
                ("email đã dùng", [("m", 2, 4, "6. Thư báo tài khoản đã tồn tại")]),
            ]),
            ("r", 2, 1, "202, cookie của lần đăng ký"),
            ("m", 0, 1, "7. Nhập mã 6 số"),
            ("m", 1, 2, "8. POST /auth/verify-otp"),
            ("m", 2, 3, "9. Khóa và kiểm mã, kiểm cookie đăng ký"),
            ("alt", [
                ("mã đúng", [
                    ("m", 2, 3, "10. Kích hoạt tài khoản, ghi hai dòng đồng ý, tạo phiên"),
                    ("r", 2, 1, "Cookie phiên, thông tin người dùng"),
                    ("r", 1, 0, "Vào trang tài khoản"),
                ]),
                ("mã sai hoặc hết hạn", [("r", 2, 1, "OTP_INVALID, OTP_LOCKED hoặc OTP_EXPIRED")]),
            ]),
        ],
    )

    d.sequence(
        "tt-dang-nhap-nhan-vien",
        [("Nhân viên", True), ("Web", False), ("Dịch vụ tài khoản", False), ("CSDL", False)],
        [
            ("m", 0, 1, "1. Nhập email, mật khẩu"),
            ("m", 1, 2, "2. POST /auth/staff/login"),
            ("m", 2, 3, "3. Tăng bộ đếm (email + IP) và (email)"),
            ("alt", [
                ("vượt giới hạn: 5 lần theo email + IP, 30 lần theo email, trong 15 phút", [
                    ("r", 2, 1, "RATE_LIMITED, kèm số giây phải chờ"),
                ]),
                ("chưa vượt", [
                    ("m", 2, 3, "4. Đọc tài khoản"),
                    ("s", 2, "5. So mật khẩu Argon2id, vai trò, trạng thái, hạn mật khẩu tạm"),
                ]),
            ]),
            ("alt", [
                ("không khớp", [("r", 2, 1, "INVALID_CREDENTIALS, một câu báo chung")]),
                ("khớp", [
                    ("m", 2, 3, "6. Trả lại lượt đếm, ghi nhật ký, tạo phiên"),
                    ("r", 2, 1, "Cookie phiên, must_change_password"),
                ]),
            ]),
            ("opt", "must_change_password = true", [
                ("r", 1, 0, "Mở trang Đổi mật khẩu"),
                ("m", 0, 1, "7. Nhập mật khẩu tạm và mật khẩu mới"),
                ("m", 1, 2, "8. POST /me/change-password"),
                ("m", 2, 3, "9. Lưu băm mới, bỏ cờ và hạn tạm, hủy phiên khác"),
                ("r", 2, 1, "204"),
            ]),
            ("r", 1, 0, "Mở trang làm việc theo vai trò"),
        ],
    )

    d.sequence(
        "tt-le-tan-huy",
        [("Lễ tân", True), ("Web", False), ("Dịch vụ nhân viên", False), ("CSDL", False),
         ("Thư, thông báo", False)],
        [
            ("m", 0, 1, "1. Bấm Hủy lịch, nhập lý do"),
            ("m", 1, 2, "2. POST /staff/appointments/{code}/cancel"),
            ("m", 2, 3, "3. Khóa tài khoản rồi khóa lịch"),
            ("alt", [
                ("lịch đã hủy", [("r", 2, 1, "200, trả lại lịch đã hủy")]),
                ("không phải Đã xác nhận hay Đã đến", [("r", 2, 1, "INVALID_STATE")]),
                ("được hủy", [
                    ("m", 2, 3, "4. Ghi cancelled, lý do, sự kiện"),
                    ("m", 2, 3, "5. Xóa ô giờ để người khác đặt"),
                    ("m", 2, 3, "6. Ghi nhật ký"),
                    ("opt", "người bệnh có tài khoản", [
                        ("m", 2, 4, "7. Xếp thư hủy lịch và thông báo"),
                    ]),
                    ("r", 2, 1, "Lịch đã hủy"),
                    ("r", 1, 0, "Báo thành công"),
                ]),
            ]),
        ],
    )

    d.sequence(
        "tt-thanh-toan-qr",
        [("Lễ tân", True), ("Web", False), ("Dịch vụ thu phí", False), ("CSDL", False),
         ("payOS", False)],
        [
            ("m", 0, 1, "1. Chọn QR, bấm Lập phiếu"),
            ("m", 1, 2, "2. POST /staff/appointments/{code}/payment"),
            ("m", 2, 3, "3. Khóa lịch, tính tiền, lưu phiếu pending"),
            ("n", 3, "Đóng giao dịch trước khi gọi payOS"),
            ("m", 2, 4, "4. Tạo liên kết thanh toán (orderCode, số tiền, hạn 15 phút)"),
            ("alt", [
                ("payOS lỗi", [
                    ("m", 2, 3, "Đổi phiếu thành cancelled"),
                    ("r", 2, 1, "PAYMENT_UNAVAILABLE (502)"),
                ]),
                ("tạo được", [
                    ("r", 4, 2, "Mã QR, số tài khoản, nội dung"),
                    ("m", 2, 3, "5. Lưu thông tin QR"),
                    ("r", 2, 1, "201, phiếu chờ kèm mã QR"),
                    ("r", 1, 0, "Hiện mã cho người bệnh quét"),
                ]),
            ]),
            ("loop", "phiếu còn chờ: web hỏi mỗi 5 giây", [
                ("m", 1, 2, "6. GET .../payment"),
                ("m", 2, 4, "7. Hỏi trạng thái (cách lần trước ít nhất 5 giây)"),
                ("r", 4, 2, "status, amountPaid"),
                ("alt", [
                    ("PAID và đủ tiền", [("m", 2, 3, "8. Ghi paid, thông báo người bệnh")]),
                    ("hủy hoặc hết hạn", [("m", 2, 3, "Ghi cancelled hoặc expired")]),
                    ("trả thiếu", [("m", 2, 3, "Giữ pending, ghi số đã nhận vào nhật ký")]),
                ]),
                ("r", 2, 1, "Phiếu mới nhất"),
            ]),
        ],
    )

    d.sequence(
        "tt-doi-soat-qr",
        [("Tiến trình nền", False), ("Dịch vụ thu phí", False), ("CSDL", False),
         ("payOS", False)],
        [
            ("n", 0, "Không dùng webhook. Người trả đóng trang vẫn được ghi nhận"),
            ("loop", "mỗi 15 giây", [
                ("m", 0, 1, "1. reconcile_payments"),
                ("m", 1, 2, "2. Lấy phiếu chờ, và phiếu hủy hoặc hết hạn chưa quá 1 giờ"),
                ("loop", "từng phiếu", [
                    ("m", 1, 3, "3. Hỏi trạng thái theo orderCode"),
                    ("r", 3, 1, "status, amountPaid"),
                    ("alt", [
                        ("phiếu chờ, PAID, đủ tiền", [("m", 1, 2, "4. Ghi paid, thông báo")]),
                        ("phiếu đã đóng mà có tiền về", [
                            ("m", 1, 2, "5. Ghi số đã nhận để lễ tân đối soát"),
                        ]),
                    ]),
                ]),
            ]),
        ],
    )

    d.sequence(
        "tt-phieu-tien-mat",
        [("Lễ tân", True), ("Web", False), ("Dịch vụ thu phí", False), ("CSDL", False),
         ("Thông báo", False)],
        [
            ("m", 0, 1, "1. Mở phiếu của lịch đã khám"),
            ("m", 1, 2, "2. GET /staff/appointments/{code}/payment"),
            ("r", 2, 1, "Các dòng phí và tổng tiền"),
            ("m", 0, 1, "3. Chọn Tiền mặt, bấm Đã thu"),
            ("m", 1, 2, "4. POST .../payment (method = cash)"),
            ("m", 2, 3, "5. Khóa lịch, tìm phiếu đang hiệu lực"),
            ("alt", [
                ("chưa khám xong, đã có phiếu, hoặc BHYT thiếu số tiền", [
                    ("r", 2, 1, "INVALID_STATE hoặc VALIDATION_ERROR"),
                ]),
                ("hợp lệ", [
                    ("m", 2, 3, "6. Lưu phiếu paid, ghi nhật ký"),
                    ("m", 2, 4, "7. Báo người bệnh có tài khoản"),
                    ("r", 2, 1, "201, phiếu đã thu"),
                ]),
            ]),
            ("opt", "bấm nhầm, hủy trong ngày", [
                ("m", 1, 2, "8. POST .../payment/void (lý do)"),
                ("m", 2, 3, "9. Ghi cancelled, lý do, nhật ký"),
                ("r", 2, 1, "Phiếu đã hủy, lập lại được"),
            ]),
        ],
    )

    d.sequence(
        "tt-ket-qua-kham",
        [("Bác sĩ", True), ("Bệnh nhân", True), ("Web", False), ("Dịch vụ khám", False),
         ("CSDL", False)],
        [
            ("m", 0, 2, "1. Nhập chẩn đoán, lời dặn, đơn thuốc"),
            ("m", 2, 3, "2. PUT /staff/appointments/{code}/result"),
            ("m", 3, 4, "3. Khóa lịch của chính bác sĩ"),
            ("alt", [
                ("lịch của bác sĩ khác", [("r", 3, 2, "NOT_FOUND")]),
                ("quá 24 giờ sau khi hoàn thành", [("r", 3, 2, "INVALID_STATE")]),
                ("được sửa", [
                    ("m", 3, 4, "4. Lưu visit_results, ghi nhật ký"),
                    ("opt", "lịch đã completed", [("m", 3, 4, "5. Thông báo có kết quả")]),
                    ("r", 3, 2, "Kết quả đã lưu"),
                ]),
            ]),
            ("m", 1, 2, "6. Mở chi tiết lịch"),
            ("m", 2, 3, "7. GET /appointments/{code}/result"),
            ("m", 3, 4, "8. Đọc lịch thuộc tài khoản này"),
            ("r", 3, 2, "Kết quả, chỉ khi lịch đã khám xong"),
            ("r", 2, 1, "Chẩn đoán, lời dặn, đơn thuốc"),
        ],
    )

    d.sequence(
        "tt-noi-ho-so",
        [("Lễ tân", True), ("Quản trị viên", True), ("Web", False), ("Dịch vụ nhân viên", False),
         ("CSDL", False)],
        [
            ("m", 0, 2, "1. Nhập email tài khoản"),
            ("m", 2, 3, "2. POST /staff/accounts/lookup"),
            ("r", 3, 2, "Họ tên chủ tài khoản"),
            ("m", 0, 2, "3. Đối chiếu, bấm Gửi yêu cầu"),
            ("m", 2, 3, "4. POST /staff/patients/{id}/link"),
            ("m", 3, 4, "5. Kiểm điều kiện, lưu link_requests pending, ghi nhật ký"),
            ("r", 3, 2, "Hồ sơ kèm yêu cầu đang chờ"),
            ("m", 1, 2, "6. Mở trang Nối hồ sơ"),
            ("m", 2, 3, "7. GET /admin/link-requests"),
            ("r", 3, 2, "Hồ sơ và tài khoản để đối chiếu"),
            ("alt", [
                ("duyệt", [
                    ("m", 2, 3, "8. POST .../approve"),
                    ("m", 3, 4, "9. Khóa yêu cầu, hồ sơ, tài khoản; kiểm lại"),
                    ("m", 3, 4, "10. Gắn hồ sơ và lịch, thông báo người bệnh, ghi nhật ký"),
                    ("r", 3, 2, "Đã duyệt"),
                ]),
                ("từ chối", [
                    ("m", 2, 3, "11. POST .../reject (lý do)"),
                    ("m", 3, 4, "12. Ghi rejected, người và lúc quyết định"),
                    ("r", 3, 2, "Đã từ chối"),
                ]),
            ]),
        ],
    )


def states(d):
    d.state(
        "tg-lich-hen", 960, 620,
        {
            "cf": (240, 170, 180, ["Đã xác nhận", "confirmed"]),
            "ci": (540, 170, 180, ["Đã đến", "checked_in"]),
            "ip": (830, 170, 180, ["Đang khám", "in_progress"]),
            "cp": (830, 450, 180, ["Đã khám", "completed"]),
            "ca": (170, 450, 170, ["Đã hủy", "cancelled"]),
            "ns": (470, 450, 170, ["Vắng mặt", "no_show"]),
        },
        [
            ([(60, 170), (150, 170)], "đặt lịch", (105, 160), "middle"),
            ([(200, 138), (200, 70), (290, 70), (290, 138)],
             "đổi giờ (bệnh nhân tối đa 2 lần; lễ tân đổi hộ)", (245, 58), "middle"),
            ([(330, 170), (450, 170)], "lễ tân\ncheck-in", (390, 142), "middle"),
            ([(630, 170), (740, 170)], "mời vào\nkhám", (685, 142), "middle"),
            ([(830, 202), (830, 418)], "bác sĩ\nhoàn thành", (840, 300), "start"),
            ([(175, 202), (175, 418)], "bệnh nhân hủy\ntrước 4 giờ,\nlễ tân hủy hộ", (167, 285), "end"),
            ([(300, 202), (430, 418)], "quá giờ hẹn\n30 phút", (330, 340), "end"),
            ([(500, 418), (500, 202)], "lễ tân: người bệnh\nđã đến, trong ngày", (510, 345), "start"),
            ([(540, 138), (540, 34), (20, 34), (20, 450), (85, 450)],
             "lễ tân hủy khi người bệnh bỏ về", (380, 24), "middle"),
            ([(540, 482), (540, 540), (400, 540), (400, 482)],
             "lễ tân bỏ tính lần vắng (vẫn là Vắng mặt)", (470, 560), "middle"),
            ([(920, 450), (940, 450), (940, 590), (870, 590)], "", (0, 0), "middle"),
            ([(170, 482), (170, 590), (842, 590)], "", (0, 0), "middle"),
        ],
        starts=[(48, 170)],
        ends=[(856, 590)],
    )

    d.state(
        "tg-phieu-thu", 960, 500,
        {
            "pe": (330, 140, 190, ["Chờ trả", "pending"]),
            "pd": (760, 140, 190, ["Đã thu", "paid"]),
            "ex": (190, 390, 180, ["Hết hạn", "expired"]),
            "ca": (600, 390, 180, ["Đã hủy", "cancelled"]),
        },
        [
            ([(63, 140), (235, 140)], "lập phiếu QR", (145, 130), "middle"),
            ([(50, 127), (50, 40), (760, 40), (760, 108)], "lập phiếu tiền mặt", (400, 30), "middle"),
            ([(425, 140), (665, 140)], "payOS báo PAID\nvà đủ tiền", (545, 112), "middle"),
            ([(270, 172), (200, 358)], "quá 15 phút\nhoặc payOS\nbáo EXPIRED", (218, 245), "end"),
            ([(390, 172), (540, 358)],
             "lễ tân hủy mã; payOS báo\nCANCELLED, FAILED;\nkhông tạo được liên kết", (455, 275), "end"),
            ([(760, 172), (760, 390), (690, 390)],
             "hủy phiếu tiền mặt\nthu trong ngày", (770, 260), "start"),
            ([(190, 422), (190, 462), (382, 462)], "", (0, 0), "middle"),
            ([(600, 422), (600, 462), (408, 462)], "", (0, 0), "middle"),
        ],
        starts=[(50, 140)],
        ends=[(395, 462)],
    )

    d.state(
        "tg-yeu-cau-noi", 960, 370,
        {
            "pe": (330, 180, 200, ["Chờ duyệt", "pending"]),
            "ap": (780, 80, 200, ["Đã duyệt", "approved"]),
            "rj": (780, 280, 200, ["Đã từ chối", "rejected"]),
        },
        [
            ([(63, 180), (230, 180)], "lễ tân gửi\nyêu cầu", (145, 152), "middle"),
            ([(430, 165), (680, 80)], "quản trị viên duyệt\n(còn đủ điều kiện nối)", (540, 80), "middle"),
            ([(430, 195), (680, 280)], "quản trị viên từ chối,\nghi lý do", (530, 270), "middle"),
            ([(880, 80), (920, 80), (920, 166)], "", (0, 0), "middle"),
            ([(880, 280), (920, 280), (920, 195)], "", (0, 0), "middle"),
        ],
        starts=[(50, 180)],
        ends=[(920, 180)],
    )

    d.state(
        "tg-tai-khoan", 960, 500,
        {
            "tm": (750, 70, 230, ["Dùng mật khẩu tạm", "must_change_password"]),
            "pe": (260, 240, 200, ["Chờ xác thực", "pending"]),
            "ac": (750, 240, 200, ["Đang hoạt động", "active"]),
            "di": (500, 420, 190, ["Đã khóa", "disabled"]),
        },
        [
            ([(60, 227), (60, 70), (635, 70)], "quản trị viên tạo nhân viên", (340, 60), "middle"),
            ([(73, 240), (160, 240)], "đăng ký", (115, 230), "middle"),
            ([(360, 240), (650, 240)], "nhập đúng mã email,\nhoặc đăng nhập Google", (505, 212), "middle"),
            ([(720, 208), (720, 102)], "cấp lại mật khẩu", (710, 160), "end"),
            ([(790, 102), (790, 208)], "đổi mật khẩu", (800, 160), "start"),
            ([(230, 272), (230, 420), (405, 420)], "quản trị viên\nkhóa", (220, 340), "end"),
            ([(450, 388), (330, 272)], "mở khóa khi\nchưa xác thực", (405, 318), "start"),
            ([(550, 388), (680, 272)], "mở khóa", (628, 340), "start"),
            ([(790, 272), (790, 420), (595, 420)],
             "quản trị viên khóa;\nbệnh nhân tự xóa\n(không mở lại được)", (800, 325), "start"),
        ],
        starts=[(60, 240)],
    )


def draw_all(d):
    activities(d)
    sequences(d)
    states(d)
    design_structure.draw_all(d)
