"""Dựng bản đầy đủ của tài liệu phân tích thiết kế từ bản gốc trong git.

Chạy: python docs/diagrams/build_docx.py
Sau đó cập nhật mục lục bằng Word: powershell -File docs/diagrams/update_fields.ps1
"""

import copy
import io
import json
import re
import subprocess
from pathlib import Path

import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DOC = "docs/Phan-tich-thiet-ke-An-Tam.docx"
BASE_COMMIT = "ad23eff"  # bản 1.0, đọc từ đây để chạy lại được

source = subprocess.run(["git", "show", f"{BASE_COMMIT}:{DOC}"], cwd=ROOT, check=True, capture_output=True).stdout
document = docx.Document(io.BytesIO(source))
body = document.element.body
B = list(body)
TABLES = list(body.iterchildren(qn("w:tbl")))


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


design = load("design.json")
usecases = load("usecases.json")
captions = {c["file"][:-4]: c for c in design["captions"]}


# ---------- khối dựng cơ bản ----------
def clean(el):
    for tag in ("w:lastRenderedPageBreak", "w:bookmarkStart", "w:bookmarkEnd"):
        for x in list(el.iter(qn(tag))):
            x.getparent().remove(x)
    return el


def run(text, rpr=None):
    r = OxmlElement("w:r")
    if rpr is not None:
        r.append(copy.deepcopy(rpr))
    t = OxmlElement("w:t")
    t.set(qn("xml:space"), "preserve")
    t.text = text
    r.append(t)
    return r


def para(index, text=None):
    """Đoạn mới theo khuôn pPr của đoạn thứ index trong bản gốc."""
    p = OxmlElement("w:p")
    ppr = B[index].find(qn("w:pPr"))
    if ppr is not None:
        p.append(copy.deepcopy(ppr))
    if text is not None:
        first = B[index].find(".//" + qn("w:r") + "/" + qn("w:rPr"))
        p.append(run(text, first))
    return p


def h2(text):
    return para(106, text)


def h3(text):
    return para(173, text)


def h4(text):
    p = h3(text)
    p.find(qn("w:pPr")).find(qn("w:pStyle")).set(qn("w:val"), "Heading4")
    return p


def normal(text):
    return para(104, text)


def lead(text):
    return para(156, text)


def bullet(text):
    return para(107, text)


def spacer():
    return para(121)


def set_text(p, text):
    """Thay chữ của một đoạn, giữ định dạng chữ đầu tiên."""
    runs = list(p.iter(qn("w:r")))
    rpr = runs[0].find(qn("w:rPr")) if runs else None
    for child in list(p):
        if child.tag != qn("w:pPr"):
            p.remove(child)
    p.append(run(text, rpr))


def field_caption(kind, text, template):
    p = OxmlElement("w:p")
    p.append(copy.deepcopy(B[template].find(qn("w:pPr"))))

    def fld(value):
        r = OxmlElement("w:r")
        c = OxmlElement("w:fldChar")
        c.set(qn("w:fldCharType"), value)
        r.append(c)
        return r

    p.append(run(f"{kind} "))
    p.append(fld("begin"))
    r = OxmlElement("w:r")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" SEQ {kind} \\* ARABIC "
    r.append(instr)
    p.append(r)
    p.append(fld("separate"))
    p.append(run("0"))
    p.append(fld("end"))
    p.append(run(f". {text}"))
    return p


def fig_caption(text):
    return field_caption("Hình", text, 155)


def table_caption(text):
    return field_caption("Bảng", text, 119)


def picture(name, landscape=False, box=None):
    path = HERE / "png" / f"{name}.png"
    width, height = Image.open(path).size
    max_w, max_h = box or ((25.0, 13.6) if landscape else (16.0, 19.8))
    scale = min(max_w / width, max_h / height)
    cx, cy = int(width * scale * 360000), int(height * scale * 360000)
    rid, _ = document.part.get_or_add_image(str(path))
    p = copy.deepcopy(B[157])
    clean(p)
    for ext in p.iter(qn("wp:extent"), qn("a:ext")):
        if ext.get("cx"):
            ext.set("cx", str(cx))
            ext.set("cy", str(cy))
    p.find(".//" + qn("a:blip")).set(qn("r:embed"), rid)
    p.find(".//" + qn("wp:docPr")).set("descr", captions[name]["caption"])
    p.find(".//" + qn("pic:cNvPr")).set("name", f"{name}.png")
    return p


def figure(name, text=None, landscape=False, caption=None, box=None):
    info = captions[name]
    return [
        lead(text or info["description"]),
        picture(name, landscape, box),
        fig_caption(caption or info["caption"]),
    ]


# ---------- bảng ----------
def cell_write(tc, text, bold=None):
    paragraphs = tc.findall(qn("w:p"))
    model = paragraphs[0]
    rpr = model.find(".//" + qn("w:r") + "/" + qn("w:rPr"))
    for p in paragraphs:
        tc.remove(p)
    for line in str(text).split("\n"):
        p = OxmlElement("w:p")
        if model.find(qn("w:pPr")) is not None:
            p.append(copy.deepcopy(model.find(qn("w:pPr"))))
        p.append(run(line, rpr))
        tc.append(p)


def keep_next(tr, value):
    for p in tr.iter(qn("w:p")):
        ppr = p.find(qn("w:pPr"))
        if ppr is None:
            ppr = OxmlElement("w:pPr")
            p.insert(0, ppr)
        for x in ppr.findall(qn("w:keepNext")):
            ppr.remove(x)
        if value:
            style = ppr.find(qn("w:pStyle"))
            ppr.insert(0 if style is None else 1, OxmlElement("w:keepNext"))


def make_table(model, rows, widths=None, header=True, together=False):
    """Bảng mới theo khuôn bảng thứ model của bản gốc. rows không gồm hàng tiêu đề trừ khi truyền riêng."""
    table = clean(copy.deepcopy(TABLES[model]))
    old = table.findall(qn("w:tr"))
    head, sample = (old[0], old[1]) if header else (None, old[1])
    for tr in old:
        table.remove(tr)
    all_rows = []
    if header:
        all_rows.append((head, rows[0]))
        rows = rows[1:]
    all_rows += [(sample, values) for values in rows]
    for i, (pattern, values) in enumerate(all_rows):
        tr = copy.deepcopy(pattern)
        cells = tr.findall(qn("w:tc"))
        while len(cells) < len(values):
            extra = copy.deepcopy(cells[-1])
            tr.append(extra)
            cells.append(extra)
        for tc in cells[len(values):]:
            tr.remove(tc)
        for tc, value in zip(cells, values):
            cell_write(tc, value)
        keep_next(tr, (together and i < len(all_rows) - 1) or (header and i == 0))
        if header and i == 0:
            trpr = tr.find(qn("w:trPr"))
            if trpr is None:
                trpr = OxmlElement("w:trPr")
                tr.insert(0, trpr)
            if trpr.find(qn("w:tblHeader")) is None:
                trpr.append(OxmlElement("w:tblHeader"))
        table.append(tr)
    if widths:
        set_widths(table, widths)
    return table


def set_widths(table, widths):
    grid = table.find(qn("w:tblGrid"))
    for col in list(grid):
        grid.remove(col)
    for w in widths:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(w))
        grid.append(col)
    for tr in table.findall(qn("w:tr")):
        for tc, w in zip(tr.findall(qn("w:tc")), widths):
            tcw = tc.find(qn("w:tcPr")).find(qn("w:tcW"))
            tcw.set(qn("w:w"), str(w))
            tcw.set(qn("w:type"), "dxa")


def table_rows(index):
    return [[c.text for c in row.cells] for row in docx.table.Table(TABLES[index], document._body).rows]


def rewrite_table(index, rows, **kw):
    """Thay nội dung bảng thứ index của bản gốc."""
    kw.setdefault("widths", None)
    new = make_table(index, rows, **kw)
    old = TABLES[index]
    old.addprevious(new)
    body.remove(old)


def replace(start, end, elements):
    anchor = B[start]
    for el in elements:
        anchor.addprevious(el)
    for el in B[start:end]:
        body.remove(el)


def old_block(start, end):
    """Giữ lại một đoạn của bản gốc (chuyển chỗ nguyên vẹn)."""
    return [copy.deepcopy(el) for el in B[start:end]]


def titled(el, text):
    set_text(el, text)
    return el


# ---------- bìa, chương 1, 2 ----------
set_text(B[8], "Phiên bản 2.0, ngày 31/12/2026")

rewrite_table(0, [
    ["Trong phạm vi", "Ngoài phạm vi"],
    [
        "Tra cứu khoa, bác sĩ, giá, cẩm nang\n"
        "Tài khoản, đăng nhập Google, hồ sơ người thân, tự xóa tài khoản\n"
        "Đặt, đổi, hủy, nhắc lịch; báo giờ khám sớm; thêm vào lịch điện thoại\n"
        "Tiếp nhận, check-in bằng mã hoặc quét QR bằng camera, hàng đợi, khám, đánh giá\n"
        "Kết quả khám, đơn thuốc, lịch sử khám\n"
        "Thu phí sau khám bằng tiền mặt hoặc QR payOS, hủy phiếu, doanh thu\n"
        "Nối, gỡ, sửa hồ sơ lập tại quầy\n"
        "Trợ lý AI, kho tri thức\n"
        "Gửi email qua SMTP (khi cấu hình)\n"
        "Quản trị tài khoản, khoa, bác sĩ, bảng giá, nhật ký, cài đặt",
        "Hóa đơn điện tử, hoàn tiền, tính mức hưởng BHYT\n"
        "In phiếu thu và kết quả khám\n"
        "Chỉ định cận lâm sàng, tệp kết quả xét nghiệm\n"
        "Đơn thuốc điện tử liên thông\n"
        "Webhook payOS (hệ thống tự hỏi trạng thái)\n"
        "Kết nối hệ thống BHYT\n"
        "Chẩn đoán bệnh bằng trợ lý AI",
    ],
])

set_text(B[116], "Tài liệu được viết từ code đang chạy, qua năm vai trò: phân tích nghiệp vụ, lập trình backend, "
         "trải nghiệm người dùng, kiến trúc và kiểm thử. Phiên bản 2.0 bổ sung thu phí sau khám, doanh thu, kết quả khám "
         "và đơn thuốc, lịch sử khám, nối và gỡ hồ sơ, đánh vắng nhầm, báo giờ khám sớm, giới hạn theo địa chỉ IP "
         "và các thay đổi đi kèm. Tính năng in đã được bỏ.")

rewrite_table(1, [
    ["Tác nhân", "Mục tiêu", "Giới hạn"],
    ["Khách", "Tìm bác sĩ, xem giá, xem giờ trống, hỏi trợ lý", "Muốn giữ chỗ phải đăng nhập"],
    ["Bệnh nhân", "Đặt, đổi, hủy lịch cho mình và người thân; theo dõi lượt chờ; xem kết quả khám, phiếu thu; đánh giá", "Chỉ thấy dữ liệu của tài khoản mình"],
    ["Lễ tân", "Tiếp nhận, đặt hộ, đổi hộ, hủy hộ, thu phí, sửa và gửi yêu cầu nối hồ sơ, xử lý đánh vắng nhầm", "Không thấy lý do khám, ghi chú, kết quả khám; số điện thoại bị che, xem đầy đủ thì ghi nhật ký"],
    ["Bác sĩ", "Biết hôm nay khám ai, xem lần khám trước, ghi dịch vụ, kết quả, đơn thuốc, hoàn thành ca", "Chỉ thấy lịch của mình"],
    ["Quản trị viên", "Quản lý tài khoản, khoa, bác sĩ, bảng giá, đánh giá, kho tri thức, cài đặt; duyệt nối hồ sơ; xem doanh thu", "Không tự khóa mình; mọi thay đổi đều bị ghi nhật ký"],
    ["Tiến trình nền", "Nhắc lịch, tính vắng mặt, gửi thư, đối soát QR, báo giờ khám sớm, xóa dữ liệu quá hạn", "Quét mỗi 15 giây"],
    ["Claude API, Google", "Trả lời hội thoại; xác nhận danh tính", "Tùy chọn. Không có vẫn dùng được hệ thống"],
    ["payOS, máy chủ SMTP", "Tạo mã QR và cho biết trạng thái thu; chuyển thư", "Tùy chọn. Không có payOS thì chỉ thu tiền mặt"],
])

rewrite_table(2, [
    ["Quy trình", "Các bước", "Kết quả"],
    ["Đăng ký", "Nhập thông tin, đồng ý hai ô → nhận mã qua email → nhập mã", "Tài khoản hoạt động"],
    ["Đặt lịch", "Chọn bác sĩ → chọn giờ (giữ 10 phút) → chọn người khám → xác nhận", "Mã lịch và mã QR"],
    ["Đổi, hủy lịch", "Mở lịch → Đổi hoặc Hủy → xác nhận, trước giờ khám ít nhất 4 giờ", "Giờ cũ mở lại cho người khác"],
    ["Tiếp nhận và khám", "Check-in → mời vào khám → bác sĩ ghi ghi chú, kết quả, đơn thuốc, dịch vụ → hoàn thành", "Lịch “Đã khám”, mời đánh giá"],
    ["Thu phí", "Lễ tân mở lịch đã khám → lập phiếu tiền mặt hoặc QR → thu tiền", "Phiếu “Đã thu”, tính vào doanh thu"],
    ["Bác sĩ nghỉ", "Thêm ngày nghỉ → lịch bị đánh dấu cần xử lý, người bệnh được báo → đổi hoặc hủy", "Không còn lịch treo; không tính vắng mặt"],
    ["Nối hồ sơ quầy", "Lễ tân đối chiếu tên chủ tài khoản, gửi yêu cầu → quản trị viên duyệt", "Lịch cũ, kết quả, phiếu thu hiện trong tài khoản"],
    ["Nhân viên mới", "Quản trị viên tạo tài khoản → giao mật khẩu tạm → nhân viên đổi mật khẩu", "Vào đúng khu làm việc"],
    ["Hỏi trợ lý", "Gửi câu hỏi → kiểm dấu hiệu cấp cứu → gợi ý khoa, giờ → người bệnh xác nhận", "Lịch kênh Trợ lý AI, hoặc hướng dẫn gọi 115"],
    ["Đánh giá", "Bệnh nhân chấm điểm → quản trị viên duyệt", "Đánh giá hiện công khai"],
])

# 2.3 Yêu cầu chức năng
actor_groups = [
    ("Chức năng của khách và mọi người dùng đã đăng nhập", ("Khách", "Người dùng đã đăng nhập")),
    ("Chức năng của bệnh nhân", ("Bệnh nhân",)),
    ("Chức năng của lễ tân, bác sĩ và nhân viên", ("Lễ tân", "Bác sĩ", "Nhân viên")),
    ("Chức năng của quản trị viên", ("Quản trị viên",)),
    ("Chức năng chạy tự động", ("Tiến trình nền", "Hệ thống")),
]
assert sum(u["actor"] in names for _, names in actor_groups for u in usecases) == len(usecases)
block = [h2("2.3 Yêu cầu chức năng"),
         normal(f"Hệ thống có {len(usecases)} use case. Đặc tả từng use case nằm ở mục 3.2.")]
for title, names in actor_groups:
    rows = [["Mã", "Chức năng", "Trang web"]]
    staff = len(names) > 2
    for u in usecases:
        if u["actor"] in names:
            suffix = f" ({u['actor']})" if staff else ""
            rows.append([u["id"], u["name"] + suffix, u["screen"]])
    block += [table_caption(title), make_table(3, rows, widths=[1000, 4571, 3500]), spacer()]
replace(126, 142, block)

non_functional = [[x["group"], x["requirement"], x["solution"]] for x in design["requirements"]["non_functional"]]
rows = table_rows(8)
for row in rows:
    if row[0] == "Bảo mật" and "Argon2id" in row[2]:
        row[2] = "Băm Argon2id; trong 15 phút, sai 5 lần theo email kèm IP hoặc 30 lần theo email thì chặn"
rewrite_table(8, rows + non_functional)

# 2.5 Quy tắc nghiệp vụ
rules = {r["code"]: [r["code"], re.sub(r"^Sửa: ", "", r["rule"]), r["value"]] for r in design["rules"]}
for row in rules.values():
    row[1] = row[1][0].upper() + row[1][1:]
rows = table_rows(9)
rows = [rules.pop(row[0], row) for row in rows]
rows += list(rules.values())
rows = [[c.replace(" (mới)", "") for c in row] for row in rows]
rewrite_table(9, rows)

# ---------- chương 3 ----------
uc_text = {
    "uc-01-tong-quat": "Biểu đồ tổng quan gom các chức năng chính theo tác nhân.",
    "uc-02-tai-khoan": "Bệnh nhân và nhân viên đăng nhập ở hai trang riêng. Nhân viên không tự đăng ký và không dùng Google.",
    "uc-03-tra-cuu": "Các chức năng tra cứu công khai, không cần đăng nhập.",
    "uc-04-dat-lich": "Đặt lịch và đổi lịch đều phải giữ chỗ trước, nên người bệnh không mất giờ cũ khi chưa chắc có giờ mới.",
    "uc-05-sau-kham": "Sau khám: xem kết quả, phiếu thu và đánh giá bác sĩ.",
    "uc-06-le-tan-tiep-nhan": "Phần tiếp nhận và điều phối của lễ tân.",
    "uc-07-le-tan-quay": "Phần thu phí, hồ sơ người bệnh và vắng mặt tại quầy.",
    "uc-08-bac-si": "Chỉ bác sĩ của lịch được ghi ghi chú, dịch vụ, kết quả và hoàn thành ca.",
    "uc-09-quan-tri-lich": "Quản trị khoa, bác sĩ và lịch làm việc.",
    "uc-10-quan-tri-he-thong": "Quản trị nội dung, tài khoản và hệ thống.",
    "uc-11-tro-ly-ai": "Trợ lý AI chỉ giữ chỗ; đặt, đổi, hủy đều do người dùng bấm nút.",
    "uc-12-tien-trinh-nen": "Các việc tiến trình nền tự làm.",
}
uc_captions = {
    "uc-01-tong-quat": "Use case tổng quan",
    "uc-02-tai-khoan": "Use case tài khoản và đăng nhập",
    "uc-03-tra-cuu": "Use case tra cứu công khai",
    "uc-04-dat-lich": "Use case đặt lịch và quản lý lịch hẹn",
    "uc-05-sau-kham": "Use case sau khám: kết quả, phí, đánh giá",
    "uc-06-le-tan-tiep-nhan": "Use case lễ tân: tiếp nhận và điều phối",
    "uc-07-le-tan-quay": "Use case lễ tân: thu phí, hồ sơ, vắng mặt",
    "uc-08-bac-si": "Use case của bác sĩ",
    "uc-09-quan-tri-lich": "Use case quản trị bác sĩ và lịch làm việc",
    "uc-10-quan-tri-he-thong": "Use case quản trị nội dung, tài khoản, hệ thống",
    "uc-11-tro-ly-ai": "Use case trợ lý AI",
    "uc-12-tien-trinh-nen": "Use case tiến trình nền",
}
for name, caption in uc_captions.items():
    captions[name] = {"caption": caption, "description": uc_text[name]}
block = []
for name in uc_captions:
    parts = figure(name)
    block += parts[1:] if name == "uc-01-tong-quat" else parts  # hình đầu đã có lời dẫn ở trên
replace(154, 171, block)


def flows(u):
    def lines(value):
        return "\n".join(value) if value else "Không có."

    actor = u["actor"]
    if u["secondary_actors"]:
        actor += f". Phụ: {', '.join(u['secondary_actors'])}"
    rows = [
        ["Mục tiêu", u["goal"]],
        ["Tác nhân", actor.rstrip(".") + "."],
        ["Kích hoạt", u["trigger"]],
        ["Tiền điều kiện", lines(u["preconditions"])],
        ["Luồng chính", lines(u["main_flow"])],
    ]
    if u["alternate_flows"]:
        rows.append(["Luồng thay thế", "\n".join(f"{a['ref']}. {' '.join(a['steps'])}" for a in u["alternate_flows"])])
    rows.append(["Ngoại lệ", lines([f"{e['ref']}. {e['text']}" for e in u["exception_flows"]])])
    rows.append(["Hậu điều kiện", lines(u["postconditions"])])
    rows.append(["Quy tắc", lines(u["rules"])])
    return rows


groups = list(dict.fromkeys(u["group"] for u in usecases))
block = []
for n, group in enumerate(groups, 1):
    block.append(h3(f"3.2.{n} {group}"))
    for u in [x for x in usecases if x["group"] == group]:
        block += [h4(f"{u['id']} {u['name']}"), make_table(10, flows(u), header=False, together=True), spacer()]
replace(173, 221, block)

# ---------- chương 4, 5 ----------
def section(number, name, title=None):
    return [h2(f"{number} {title or captions[name]['section_title']}"), *figure(name)]


def kept(number, start, end, title):
    block = old_block(start, end)
    set_text(block[0], f"{number} {title}")
    for el in block:
        clean(el)
        if el.tag == qn("w:p"):
            text = "".join(t.text or "" for t in el.iter(qn("w:t")))
            if "(mới)" in text and el.find(".//" + qn("w:instrText")) is not None:
                for t in el.iter(qn("w:t")):
                    t.text = t.text.replace(" (mới)", "")
    return block


block = [
    *section("4.1", "hd-dang-nhap"),
    *kept("4.2", 227, 231, "Đặt lịch khám"),
    *section("4.3", "hd-tiep-nhan-kham"),
    *section("4.4", "hd-bac-si-nghi"),
    *kept("4.5", 239, 243, "Cấp tài khoản cho nhân viên"),
    *kept("4.6", 243, 247, "Hỏi trợ lý AI"),
]
for n, name in enumerate(["hd-thu-phi", "hd-huy-phieu", "hd-ket-qua-kham", "hd-noi-ho-so", "hd-danh-vang-nham"], 7):
    block += section(f"4.{n}", name)
replace(223, 247, block)

block = [
    *section("5.1", "tt-dang-ky"),
    *section("5.2", "tt-dang-nhap-nhan-vien"),
    *kept("5.3", 257, 261, "Giữ chỗ"),
    *kept("5.4", 261, 265, "Xác nhận đặt lịch"),
    *kept("5.5", 265, 269, "Tiếp nhận và khám"),
    *section("5.6", "tt-le-tan-huy"),
    *kept("5.7", 273, 277, "Tạo và khóa tài khoản"),
    *kept("5.8", 277, 281, "Hỏi trợ lý AI"),
]
for n, name in enumerate(["tt-thanh-toan-qr", "tt-doi-soat-qr", "tt-phieu-tien-mat", "tt-ket-qua-kham", "tt-noi-ho-so"], 9):
    block += section(f"5.{n}", name)
replace(249, 281, block)

# ---------- chương 6, 7 ----------
block = []
for n, name in enumerate(["tg-lich-hen", "tg-phieu-thu", "tg-yeu-cau-noi", "tg-tai-khoan"], 1):
    block += section(f"6.{n}", name)
replace(282, 290, block)

classes = ["lop-tong-quan", "lop-tai-khoan", "lop-danh-muc", "lop-dat-lich", "lop-kham-thu-phi", "lop-tro-ly", "lop-he-thong"]
block = []
for n, name in enumerate(classes, 5):
    heading = h2(f"6.{n} {captions[name]['section_title']}")
    if n > 5:
        heading.find(qn("w:pPr")).append(OxmlElement("w:pageBreakBefore"))
    description = captions[name]["description"]
    if name == "lop-tong-quan":
        description += " Đây là lớp mức phân tích: thuộc tính nằm ở models.py, thao tác nằm ở tầng services."
    block += [heading, *figure(name, description, landscape=True)]
replace(291, 295, block)

erds = ["erd-tong-quan", "erd-tai-khoan", "erd-danh-muc", "erd-dat-lich", "erd-kham-thu-phi", "erd-tro-ly", "erd-thong-bao-he-thong"]
block = []
for n, name in enumerate(erds, 1):
    heading = h2("7.1 Mô hình quan hệ") if n == 1 else h3(f"7.1.{n - 1} {captions[name]['section_title']}")
    if n > 1:
        heading.find(qn("w:pPr")).append(OxmlElement("w:pageBreakBefore"))
    description = captions[name]["description"]
    if n == 1:
        description = "CSDL PostgreSQL có 32 bảng, chia sáu nhóm. Các hình sau tách theo nhóm; mũi tên chỉ hướng tham chiếu chính."
    # hình tổng quan nằm cùng trang với tiêu đề chương nên thấp hơn
    block += [heading, *figure(name, description, landscape=True, box=(25.0, 11.0) if n == 1 else (25.0, 13.4))]
replace(296, 302, block)

# 7.2 danh sách bảng
tables = design["tables"]
assert len(tables) == 32
set_text_caption = table_caption("Danh sách 32 bảng")
replace(304, 305, [set_text_caption])
rewrite_table(26, [["Bảng", "Nhóm", "Ý nghĩa"]] + [[t["name"], t["group"], t["purpose"]] for t in tables],
              widths=[2500, 2400, 4171])

rows = table_rows(27)
rows = [[c.replace(" (mới)", "") for c in row] for row in rows]
rows += [
    ["Duy nhất payments (appointment_id) khi phiếu chờ trả hoặc đã thu", "Mỗi lịch chỉ có một phiếu thu đang hiệu lực"],
    ["Duy nhất payments (order_code)", "Một mã giao dịch payOS chỉ gắn với một phiếu"],
    ["Khóa chính visit_results (appointment_id)", "Mỗi lịch một kết quả khám"],
    ["Duy nhất appointment_services (appointment_id, service_code)", "Một dịch vụ không bị ghi hai dòng cho cùng một lịch"],
    ["Duy nhất link_requests (patient_id) khi đang chờ", "Mỗi hồ sơ chỉ có một yêu cầu nối chờ duyệt"],
]
rewrite_table(27, rows)

replace(311, 313, [
    h2("7.4 Các đợt thay đổi CSDL"),
    lead("Lược đồ được dựng bằng Alembic. Bảng dưới liệt kê các bản thay đổi theo thứ tự; từ điển chi tiết từng cột nằm ở Phụ lục A."),
    table_caption("Các bản thay đổi CSDL"),
    make_table(27, [
        ["Migration", "Nội dung"],
        ["0001_init", "Lược đồ ban đầu"],
        ["0002_google_sub", "Định danh đăng nhập Google cho tài khoản"],
        ["0003_account_admin", "Mật khẩu tạm, lần đăng nhập gần nhất, mỗi hồ sơ bác sĩ một tài khoản"],
        ["0004_care_flow", "Lịch cần xử lý, bảng consents, hạn mật khẩu tạm và các cột đi kèm quy trình chăm sóc"],
        ["0005_kb_embedding", "Vector của đoạn tri thức (pgvector)"],
        ["0006_payments", "Bảng appointment_services và payments"],
        ["0007_visits", "Bảng visit_results, cờ báo giờ khám sớm"],
        ["0008_link_requests", "Bảng link_requests, gỡ lần vắng đánh nhầm"],
    ], widths=[2700, 6371]),
    spacer(),
])

# ---------- chương 8 ----------
set_text(B[315], "Trang web chỉ gọi API qua một lớp chung trong lib. Router kiểm quyền rồi chuyển việc cho services. "
         "Services không tự kết thúc giao dịch, nên một thao tác hoặc thành công trọn vẹn, hoặc không đổi gì. "
         "payOS được gọi qua một mô-đun riêng và không bao giờ gọi khi đang giữ khóa CSDL.")
replace(316, 318, [picture("kt-thanh-phan"), fig_caption("Biểu đồ thành phần")])
replace(319, 322, [
    normal(captions["kt-trien-khai"]["description"] + " Next.js chuyển tiếp các yêu cầu /api sang FastAPI."),
    picture("kt-trien-khai"),
    fig_caption(captions["kt-trien-khai"]["caption"]),
    *figure("kt-trien-khai-may-chu",
            captions["kt-trien-khai-may-chu"]["description"] + " Cấu hình mới kiểm cú pháp, chưa chạy thử trên máy chủ thật."),
])
rewrite_table(28, [
    ["Lớp", "Công nghệ"],
    ["Giao diện", "Next.js 16, React 19, TypeScript, Tailwind CSS, TanStack Query; quét QR bằng camera"],
    ["API", "Python 3.13, FastAPI, SQLAlchemy, Alembic, Pydantic"],
    ["Dữ liệu", "PostgreSQL 16 (pgvector) trong Docker"],
    ["Trợ lý AI", "Luật, tìm kiếm BM25 kết hợp ngữ nghĩa (multilingual-e5-small); Claude khi có khóa API"],
    ["Dịch vụ ngoài (tùy chọn)", "payOS (QR), SMTP (thư), Google (đăng nhập)"],
    ["Triển khai", "Docker Compose, Caddy (HTTPS)"],
    ["Kiểm thử", "pytest, Playwright, axe"],
])
rows = table_rows(29)
updates = {
    "apps/api/app/services": "Nghiệp vụ. booking.py là lõi đặt lịch; payments.py thu phí; visits.py kết quả khám; accounts.py tài khoản",
    "apps/api/app/core": "Quyền, phiên, mật khẩu, giới hạn tần suất, nhật ký, đồng hồ",
    "apps/api/app/models.py, alembic/": "32 bảng và các bản thay đổi CSDL",
    "apps/api/tests": "g0 nền, g1 tài khoản và quản trị, g2 đặt lịch và thu phí, g3 AI, g7 bảo mật và tải",
    "docs": "Hợp đồng kỹ thuật, tài liệu này, biểu đồ, báo cáo phân tích",
}
rows = [[r[0], updates.get(r[0], r[1].replace(" (mới)", ""))] for r in rows]
rows.insert(8, ["apps/api/app/payos.py", "Gọi payOS: tạo mã QR, hỏi trạng thái, hủy mã"])
rows.append(["deploy", "Dockerfile, docker-compose, Caddyfile để đưa lên máy chủ"])
rewrite_table(29, rows)

replace(330, 337, [
    normal("Cấu trúc hiện tại dễ theo: tìm code của một chức năng chỉ cần xem router, schema và service cùng tên. "
           "Đề xuất ở bản 1.0 về việc cho trợ lý chạy lại giao dịch khi bị khóa chéo CSDL đã làm xong. "
           "Các chỗ còn nên chỉnh, xếp theo thứ tự ưu tiên:"),
    para(332, "Chuyển nghiệp vụ kho tri thức từ routers/admin_ai.py sang services."),
    para(333, "Gom các hàm còn viết trùng: tính tuổi (booking.py, patients.py), đếm lịch sắp tới."),
    para(334, "Tách services/booking.py thành phần ô giờ và phần đặt lịch."),
    para(335, "Thêm bài thử trình duyệt vào scripts/check.ps1."),
    normal("Không nên tách microservice hay thêm tầng repository lúc này: thêm tệp mà không bớt lỗi."),
])

# ---------- chương 9 ----------
rows = [[c.replace(" (mới)", "") for c in row] for row in table_rows(30)]
for row in rows:
    if row[0] == "Lễ tân: người bệnh đến":
        row[1] = "1. Mở Check-in, gõ mã lịch hoặc tên, hoặc quét mã QR bằng camera\n2. Bấm Check-in\n3. Khi bác sĩ rảnh, bấm Mời vào khám"
    if row[0] == "Bác sĩ: khám":
        row[1] = ("1. Mở Lịch khám hôm nay, chọn người bệnh, xem các lần khám trước\n2. Bấm Bắt đầu khám, ghi chú\n"
                  "3. Chọn dịch vụ đã làm, ghi kết quả và đơn thuốc, bấm Lưu kết quả\n4. Bấm Hoàn thành khám")
    if row[0] == "Quản trị viên: bác sĩ nghỉ":
        row[1] = ("1. Mở Bác sĩ và lịch làm việc, bấm Sửa, chọn Ngày nghỉ\n2. Chọn ngày, xem lịch bị ảnh hưởng, bấm Lưu\n"
                  "3. Người bệnh được báo; lễ tân xử lý phần còn lại ở mục Cần xử lý")
rows += [
    ["Bệnh nhân: xem kết quả, phiếu thu", "1. Mở Lịch hẹn, chọn lịch đã khám\n2. Xem kết quả khám, đơn thuốc và phiếu thu"],
    ["Bệnh nhân: chờ giờ sớm hơn", "1. Mở lịch Đã xác nhận\n2. Bật Báo khi có giờ sớm hơn\n3. Khi có thông báo, tự bấm Đổi lịch"],
    ["Bệnh nhân: xóa tài khoản", "1. Mở Cài đặt, tải dữ liệu nếu cần\n2. Bấm Xóa tài khoản, nhập mật khẩu, xác nhận"],
    ["Lễ tân: thu phí", "1. Mở Thu phí, chọn lịch đã khám\n2. Kiểm các dòng tiền; lịch BHYT nhập số người bệnh trả và ghi chú\n3. Bấm Thu tiền mặt hoặc Tạo mã QR, chờ Đã thu"],
    ["Lễ tân: thu nhầm", "1. Mở phiếu tiền mặt thu trong ngày\n2. Bấm Hủy phiếu thu nhầm, ghi lý do\n3. Lập phiếu mới"],
    ["Lễ tân: nối hồ sơ quầy", "1. Mở Tra cứu bệnh nhân, chọn hồ sơ\n2. Nhập email, đối chiếu tên chủ tài khoản\n3. Gửi yêu cầu, chờ quản trị viên duyệt"],
    ["Lễ tân: đánh vắng nhầm", "1. Tìm lịch Vắng mặt\n2. Người bệnh có mặt trong ngày: bấm Đã đến; nếu không: bấm Gỡ vắng mặt\n3. Ghi lý do, xác nhận"],
    ["Quản trị viên: duyệt nối hồ sơ", "1. Mở Duyệt nối hồ sơ\n2. Đối chiếu hồ sơ và tài khoản\n3. Bấm Duyệt, hoặc Từ chối kèm lý do"],
    ["Quản trị viên: xem doanh thu", "1. Mở Tổng quan\n2. Chọn khoảng ngày, xem tiền mặt, QR, phiếu đã hủy"],
]
rewrite_table(30, rows)

replace(348, 349, [
    h2("9.3 Màn hình bổ sung và một số ảnh màn hình"),
    lead("Bảng dưới mô tả các màn hình và khối giao diện bổ sung ở phiên bản 2.0."),
    table_caption("Màn hình và khối giao diện bổ sung"),
    make_table(3, [
        ["Vai trò", "Trang", "Nội dung"],
        ["Lễ tân", "/le-tan/thu-phi", "Danh sách lịch trong ngày và lịch chưa thu; lập phiếu tiền mặt hoặc QR, hủy mã, hủy phiếu thu nhầm"],
        ["Lễ tân", "/le-tan/can-xu-ly", "Lịch bị ảnh hưởng và lịch cũ chưa đóng; đổi hộ, hủy hộ, xem số điện thoại"],
        ["Lễ tân", "/le-tan/tra-cuu", "Sửa hồ sơ lập tại quầy, gửi yêu cầu nối, gỡ hồ sơ nối nhầm"],
        ["Lễ tân", "/le-tan/check-in", "Nhập mã hoặc quét QR bằng camera"],
        ["Bác sĩ", "/bs", "Chọn dịch vụ đã làm, ghi kết quả và đơn thuốc, xem lần khám trước"],
        ["Quản trị viên", "/quan-tri/noi-ho-so", "Duyệt, từ chối yêu cầu nối hồ sơ"],
        ["Quản trị viên", "/quan-tri", "Khối doanh thu và danh sách phiếu đã hủy"],
        ["Bệnh nhân", "/tai-khoan/lich-hen/[ma]", "Lượt chờ, phiếu thu, kết quả khám, thêm vào lịch điện thoại, báo giờ sớm"],
        ["Bệnh nhân", "/tai-khoan/cai-dat", "Tải dữ liệu, xóa tài khoản"],
    ], widths=[1600, 2900, 4571]),
    spacer(),
    lead("Các ảnh dưới chụp ở đợt nâng cấp quản trị; thanh menu hiện nay có thêm một số mục."),
])

# ---------- chương 10 ----------
set_text(B[362], "10.1 Đã thực hiện qua các đợt nâng cấp")
rows = [[c.replace(" (mới)", "") for c in row] for row in table_rows(31)]
rows += [
    ["Không thu phí trên hệ thống", "Phiếu thu tiền mặt hoặc QR payOS, hủy phiếu thu nhầm, doanh thu"],
    ["Không có kết quả khám", "Bác sĩ ghi kết quả, đơn thuốc; người bệnh xem lại; bác sĩ xem lần khám trước"],
    ["Hồ sơ lập tại quầy tách rời tài khoản web", "Lễ tân gửi yêu cầu nối, quản trị viên duyệt; sửa và gỡ được"],
    ["Đánh vắng nhầm không sửa được", "Đưa về Đã đến hoặc bỏ tính lần vắng, có ghi lý do"],
    ["Chỉ giới hạn theo email", "Đếm theo email kèm IP, theo email và theo IP"],
    ["Người bệnh không biết khi có giờ sớm hơn", "Bật báo giờ khám sớm; thêm lịch vào lịch điện thoại"],
    ["Thư chỉ nằm trong hộp thư demo", "Gửi qua SMTP khi cấu hình, thử lại tối đa 10 lần"],
    ["Khoa, bác sĩ mới phải thêm bằng dữ liệu mẫu", "Quản trị viên thêm khoa, bác sĩ, tải ảnh trên web"],
    ["Không tự xóa được tài khoản", "Người bệnh tải dữ liệu và tự xóa tài khoản"],
]
rewrite_table(31, rows)
rewrite_table(32, [
    ["Đợt", "Chức năng", "Lý do", "Công sức"],
    ["1", "Người có chuyên môn y duyệt luật cấp cứu và bài cẩm nang", "Điều kiện trước khi cho người thật dùng", "L"],
    ["1", "Chạy thử bộ triển khai Docker trên máy chủ nháp", "Cấu hình mới kiểm cú pháp", "M"],
    ["1", "Chạy lại trọn bộ test máy chủ và trình duyệt", "Sau đợt sửa cuối mới chạy lại theo tệp", "S"],
    ["2", "Webhook payOS", "Biết tiền về sớm hơn, đỡ phải hỏi định kỳ", "M"],
    ["2", "Quản trị viên tra cứu mọi lịch hẹn", "Giải quyết khiếu nại", "M"],
    ["2", "Xem và đăng xuất từng thiết bị; xác thực hai bước cho quản trị viên", "Tăng an toàn tài khoản", "M"],
    ["3", "Hóa đơn điện tử, hoàn tiền, tính mức hưởng BHYT", "Ngoài phạm vi đồ án hiện tại", "L"],
    ["3", "Chỉ định cận lâm sàng kèm tệp kết quả; đơn thuốc điện tử liên thông", "Ngoài phạm vi đồ án hiện tại", "L"],
], widths=[700, 4000, 3300, 1071])

# ---------- chương 11 ----------
replace(373, 377, [
    table_caption("Phạm vi kiểm thử tự động của máy chủ"),
    make_table(33, [
        ["Nhóm", "Nội dung"],
        ["Nền, quyền, CSDL (g0)", "Mã lỗi, quyền từng API, migration, ràng buộc"],
        ["Tài khoản, quản trị (g1)", "Đăng ký, đăng nhập, tài khoản, bảng giá, nhật ký, giới hạn tần suất"],
        ["Đặt lịch, nhân viên (g2)", "Giữ chỗ, đặt, đổi, hủy, tiến trình nền, thu phí, kết quả khám, nối hồ sơ"],
        ["Trợ lý AI (g3)", "Luật cấp cứu, hội thoại, kho tri thức"],
        ["Bảo mật, tranh chấp (g7)", "Ma trận quyền, CSRF, tranh cùng một giờ"],
    ], widths=[2900, 6171]),
    spacer(),
    normal("Lần chạy đầy đủ cuối cùng của máy chủ có 999 bài test. Các bài hỏng trong lần đó đã được sửa và chạy lại theo "
           "từng tệp; chưa chạy lại trọn bộ sau đó. Bộ thử trên trình duyệt chưa được chạy lại sau các thay đổi cuối, "
           "nên tài liệu không nêu số liệu mới."),
])

rows = [[c.replace(" (mới)", "") for c in row] for row in table_rows(34)]
extra = [
    ["Ghi dịch vụ", "Bác sĩ đang khám chọn hai dịch vụ, bấm Hoàn thành", "Lễ tân thấy phí khám và hai dịch vụ ở mục Thu phí"],
    ["Thu tiền mặt", "Lễ tân mở Thu phí, chọn lịch vừa khám, bấm Thu tiền mặt", "Phiếu “Đã thu”; bệnh nhân thấy phiếu ở trang lịch"],
    ["Hủy phiếu thu nhầm", "Hủy phiếu vừa thu, ghi lý do", "Lập được phiếu mới; doanh thu liệt kê phiếu đã hủy riêng"],
    ["Thu bằng QR (cần khóa payOS)", "Bấm Tạo mã QR, chuyển khoản thử", "Chỉ sang “Đã thu” khi payOS báo trả đủ"],
    ["Kết quả khám", "Bác sĩ ghi kết quả, đơn thuốc; hoàn thành; bệnh nhân mở lịch", "Thấy kết quả và đơn thuốc, không thấy ghi chú nội bộ"],
    ["Nối hồ sơ", "Lễ tân gửi yêu cầu nối; quản trị viên duyệt", "Trước khi duyệt tài khoản không thấy lịch; sau khi duyệt thì thấy"],
    ["Đánh vắng nhầm", "Với lịch vắng trong ngày, bấm Đã đến, ghi lý do", "Lịch vào hàng đợi, không tính vắng"],
    ["Lịch cần xử lý", "Thêm ngày nghỉ cho bác sĩ có lịch", "Lịch hiện ở mục Cần xử lý; bệnh nhân được báo, đổi không vướng hạn"],
    ["Báo giờ sớm", "Bật báo giờ sớm; người khác hủy một giờ sớm hơn (cách ít nhất 24 giờ)", "Có thông báo, lịch không tự đổi"],
    ["Xóa tài khoản", "Bệnh nhân không còn lịch chưa khám bấm Xóa tài khoản", "Không đăng nhập lại được; lịch đã khám vẫn còn ẩn danh"],
]
start = len(rows)
rows += [[f"AC-{start + i:02d}", name, steps, expected, " "] for i, (name, steps, expected) in enumerate(extra)]
rewrite_table(34, rows)

replace(383, 389, [
    bullet("Luật cấp cứu chưa được người có chuyên môn y duyệt và vẫn có thể bỏ sót."),
    bullet("Nhánh Claude mới gọi API thật vài lượt thử, chưa đo trên bộ câu đánh giá."),
    bullet("Gửi thư qua SMTP mới thử với Gmail, chưa thử tên miền riêng."),
    bullet("Quét QR bằng camera chưa thử với máy ảnh thật."),
    bullet("Cấu hình triển khai Docker chưa chạy thử trên máy chủ."),
    bullet("Chưa có hóa đơn điện tử, hoàn tiền, in phiếu thu hay kết quả khám."),
    bullet("Chưa thử trên Firefox, Safari và trình đọc màn hình."),
    bullet("Phiên của lễ tân có thể không tự hết sau 30 phút nếu trình duyệt không gửi dấu hiệu không thao tác."),
])

# ---------- Phụ lục A ----------
set_text(B[390], "Bảng dưới liệt kê đủ 32 bảng theo models.py. PK là khóa chính, FK là khóa ngoại, U là duy nhất; "
         "cột “Trống” cho biết có được để trống không; ts là timestamptz.")
block = []
for n, t in enumerate(tables, 1):
    rows = [["Cột", "Kiểu", "Trống", "Khóa", "Ý nghĩa"]] + [
        [c["name"], c["type"].replace("timestamptz", "ts"), "Có" if c["null"] else "Không", c["key"], c["note"]]
        for c in t["columns"]
    ]
    block += [h3(f"A.{n} {t['name']}"), lead(t["purpose"] + "."),
              make_table(35, rows, widths=[2350, 1250, 900, 1500, 3071]), spacer()]
replace(391, 499, block)

# ---------- danh mục bảng ----------
toc = OxmlElement("w:p")
toc.append(copy.deepcopy(B[69].find(qn("w:pPr"))))
for kind, value in (("fldChar", "begin"), ("instrText", ' TOC \\h \\z \\c "Bảng" '), ("fldChar", "separate"),
                    ("t", "(cập nhật trường để hiện danh mục)"), ("fldChar", "end")):
    r = OxmlElement("w:r")
    el = OxmlElement(f"w:{kind}")
    if kind == "fldChar":
        el.set(qn("w:fldCharType"), value)
    else:
        el.text = value
        el.set(qn("xml:space"), "preserve")
    r.append(el)
    toc.append(r)
title = clean(copy.deepcopy(B[67]))
set_text(title, "Danh mục bảng")
ppr = title.find(qn("w:pPr"))
if ppr.find(qn("w:pageBreakBefore")) is None:
    ppr.append(OxmlElement("w:pageBreakBefore"))
B[101].addnext(title)
title.addnext(toc)

# ---------- hoàn thiện: số hình, số bảng, ảnh mồ côi ----------
counts = {}
for p in body.iter(qn("w:p")):
    instr = "".join(i.text or "" for i in p.iter(qn("w:instrText")))
    match = re.search(r"^\s*SEQ (Hình|Bảng)", instr)
    if not match:
        continue
    kind = match[1]
    counts[kind] = counts.get(kind, 0) + 1
    seen = False
    for r in p.findall(qn("w:r")):
        c = r.find(qn("w:fldChar"))
        if c is not None and c.get(qn("w:fldCharType")) == "separate":
            seen = True
        elif seen and r.find(qn("w:t")) is not None:
            r.find(qn("w:t")).text = str(counts[kind])
            break

# Bỏ dấu "(mới)" còn sót trong phần thân (mục lục sẽ được cập nhật lại).
for t in body.iter(qn("w:t")):
    if t.text and " (mới)" in t.text:
        t.text = t.text.replace(" (mới)", "")

for n, doc_pr in enumerate(body.iter(qn("wp:docPr")), 1):
    doc_pr.set("id", str(n))

used = {b.get(qn("r:embed")) for b in body.iter(qn("a:blip"))}
for rid, rel in list(document.part.rels.items()):
    if rel.reltype.endswith("/image") and rid not in used:
        del document.part.rels[rid]

document.save(str(ROOT / DOC))
print("Hình:", counts.get("Hình"), "Bảng:", counts.get("Bảng"))
