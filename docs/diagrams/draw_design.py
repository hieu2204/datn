"""Sinh các biểu đồ thiết kế (hd-, tt-, tg-, lop-, erd-, kt-) và design.json.

Chạy bằng Python của API (cần sqlalchemy, Pillow), từ gốc dự án:
    apps/api/.venv/Scripts/python docs/diagrams/draw_design.py
rồi xuất ảnh: node docs/diagrams/render.mjs <tiền tố>
"""

import sys
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE / "svg"

INK, LINE, TEXT = "#34495e", "#34495e", "#1b2a3a"
FILL, HEAD, NOTE, NOTE_EDGE = "#eef4fc", "#d6e4f5", "#fff8dc", "#b8a560"
MUTED, FRAME, SOFT = "#5f7186", "#6b7f95", "#8a9bb0"

_FONTS: dict = {}


def width_of(s: str, size: float, bold: bool = False) -> float:
    key = (round(size * 4), bold)
    if key not in _FONTS:
        name = "arialbd.ttf" if bold else "arial.ttf"
        _FONTS[key] = ImageFont.truetype(f"C:/Windows/Fonts/{name}", key[0])
    return _FONTS[key].getlength(s) / 4


def wrap(s: str, maxw: float, size: float, bold: bool = False) -> list[str]:
    lines: list[str] = []
    for part in s.split("\n"):
        line = ""
        for word in part.split(" "):
            trial = f"{line} {word}".strip()
            if line and width_of(trial, size, bold) > maxw:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
    return lines


class Svg:
    def __init__(self) -> None:
        self.back: list[str] = []
        self.body: list[str] = []
        self.top: list[str] = []

    def rect(self, x, y, w, h, fill="#fff", stroke=INK, sw=1.4, rx=0, layer=None, dash=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        (self.body if layer is None else layer).append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{extra}/>'
        )

    def text(self, x, y, s, size=15, anchor="middle", bold=False, italic=False, color=TEXT,
             layer=None):
        style = (' font-weight="bold"' if bold else "") + (' font-style="italic"' if italic else "")
        (self.body if layer is None else layer).append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" '
            f'fill="{color}"{style}>{escape(s)}</text>'
        )

    def block(self, cx, cy, lines, size=15, **kw):
        lh = size * 1.3
        y = cy - lh * (len(lines) - 1) / 2 + size * 0.35
        for line in lines:
            self.text(cx, y, line, size, **kw)
            y += lh

    def line(self, pts, dash=False, stroke=LINE, sw=1.5, layer=None):
        d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        extra = ' stroke-dasharray="7 5"' if dash else ""
        (self.body if layer is None else layer).append(
            f'<polyline points="{d}" fill="none" stroke="{stroke}" stroke-width="{sw}"{extra}/>'
        )

    def arrow(self, pts, dash=False, open_head=False, layer=None):
        layer = self.body if layer is None else layer
        self.line(pts, dash, layer=layer)
        (x1, y1), (x2, y2) = pts[-2], pts[-1]
        length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1
        ux, uy = (x2 - x1) / length, (y2 - y1) / length
        a = (x2 - 11 * ux - 5.5 * uy, y2 - 11 * uy + 5.5 * ux)
        b = (x2 - 11 * ux + 5.5 * uy, y2 - 11 * uy - 5.5 * ux)
        if open_head:
            self.line([a, (x2, y2), b], layer=layer)
        else:
            layer.append(
                f'<polygon points="{a[0]:.1f},{a[1]:.1f} {x2:.1f},{y2:.1f} '
                f'{b[0]:.1f},{b[1]:.1f}" fill="{LINE}"/>'
            )

    def label(self, x, y, lines, size=14, anchor="middle", italic=False, bold=False):
        """Chữ trên đường nối, có nền trắng để không bị nét đè."""
        lh = size * 1.25
        for i, line in enumerate(lines):
            w = width_of(line, size, bold) + 6
            left = x - w / 2 if anchor == "middle" else (x - 3 if anchor == "start" else x - w + 3)
            yy = y + i * lh
            self.rect(left, yy - size * 0.9, w, lh, fill="#fff", stroke="none", layer=self.top)
            self.text(x, yy, line, size, anchor, bold=bold, italic=italic, layer=self.top)

    def save(self, name, w, h):
        parts = "".join(self.back + self.body + self.top)
        (OUT / f"{name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
            f'viewBox="0 0 {w:.0f} {h:.0f}" font-family="Arial, sans-serif">'
            f'<rect width="100%" height="100%" fill="#fff"/>{parts}</svg>',
            encoding="utf-8",
        )


# --- Biểu đồ hoạt động ------------------------------------------------------


def activity(name, lanes, nodes, edges, lane_w=None, gap=34):
    """nodes: (id, lane, row, kind, text); kind: s (đầu), e (cuối), a (việc), d (quyết định).

    edges: (from, to, nhãn, kiểu). Kiểu: None tự chọn; "gl"/"gr" vòng theo mép cột.
    """
    svg = Svg()
    lane_w = lane_w or {2: 450, 3: 330}[len(lanes)]
    size = 15.5
    boxes = {}
    for nid, lane, row, kind, label in nodes:
        if kind == "a":
            w = lane_w - 40
            lines = wrap(label, w - 24, size)
            h = 22 + 20 * len(lines)
        elif kind == "d":
            w = lane_w - 64
            lines = wrap(label, w * 0.62, 14.5)
            h = 46 + 24 * len(lines)
        else:
            w = h = 34
            lines = []
        boxes[nid] = {"lane": lane, "row": row, "kind": kind, "w": w, "h": h, "lines": lines}

    heights: dict[int, float] = {}
    for b in boxes.values():
        heights[b["row"]] = max(heights.get(b["row"], 0), b["h"])
    y, centers = 62.0, {}
    for row in sorted(heights):
        centers[row] = y + gap / 2 + heights[row] / 2
        y += heights[row] + gap
    total_h = y + 20
    total_w = lane_w * len(lanes) + 24

    for i, title in enumerate(lanes):
        x = 12 + i * lane_w
        svg.rect(x, 12, lane_w, total_h - 24, fill="#fbfdff" if i % 2 else "#fff",
                 stroke=SOFT, layer=svg.back)
        svg.rect(x, 12, lane_w, 40, fill=HEAD, stroke=SOFT, layer=svg.back)
        svg.text(x + lane_w / 2, 38, title, 16.5, bold=True, layer=svg.back)

    for b in boxes.values():
        cx = 12 + b["lane"] * lane_w + lane_w / 2
        cy = centers[b["row"]]
        b["cx"], b["cy"] = cx, cy
        w, h = b["w"], b["h"]
        if b["kind"] == "a":
            svg.rect(cx - w / 2, cy - h / 2, w, h, fill=FILL, rx=14)
            svg.block(cx, cy, b["lines"], size)
        elif b["kind"] == "d":
            svg.body.append(
                f'<polygon points="{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} '
                f'{cx - w / 2},{cy}" fill="{NOTE}" stroke="{INK}" stroke-width="1.4"/>'
            )
            svg.block(cx, cy, b["lines"], 14.5)
        else:
            if b["kind"] == "s":
                svg.body.append(f'<circle cx="{cx}" cy="{cy}" r="14" fill="{INK}"/>')
            else:
                svg.body.append(
                    f'<circle cx="{cx}" cy="{cy}" r="15" fill="#fff" stroke="{INK}" '
                    f'stroke-width="2"/><circle cx="{cx}" cy="{cy}" r="9" fill="{INK}"/>'
                )

    for edge in edges:
        a, b, text, mode = (list(edge) + [None, None])[:4]
        s, t = boxes[a], boxes[b]
        side = 1 if t["cx"] > s["cx"] else -1
        if mode in ("gl", "gr"):
            d = -1 if mode == "gl" else 1
            gx = 12 + s["lane"] * lane_w + (7 if d < 0 else lane_w - 7)
            end = 1 if gx > t["cx"] else -1
            pts = [(s["cx"] + d * s["w"] / 2, s["cy"]), (gx, s["cy"]), (gx, t["cy"]),
                   (t["cx"] + end * t["w"] / 2, t["cy"])]
        elif s["row"] == t["row"]:
            pts = [(s["cx"] + side * s["w"] / 2, s["cy"]), (t["cx"] - side * t["w"] / 2, t["cy"])]
        elif s["lane"] == t["lane"]:
            pts = [(s["cx"], s["cy"] + s["h"] / 2), (t["cx"], t["cy"] - t["h"] / 2)]
        elif s["kind"] == "d" or mode == "hv":
            up = t["cy"] < s["cy"]
            pts = [(s["cx"] + side * s["w"] / 2, s["cy"]), (t["cx"], s["cy"]),
                   (t["cx"], t["cy"] + (t["h"] / 2 if up else -t["h"] / 2))]
        elif mode == "vh":
            pts = [(s["cx"], s["cy"] + s["h"] / 2), (s["cx"], t["cy"]),
                   (t["cx"] + (-side) * t["w"] / 2, t["cy"])]
        else:
            mid = centers[t["row"]] - heights[t["row"]] / 2 - gap / 2
            pts = [(s["cx"], s["cy"] + s["h"] / 2), (s["cx"], mid), (t["cx"], mid),
                   (t["cx"], t["cy"] - t["h"] / 2)]
        svg.arrow(pts)
        if text:
            (x1, y1), (x2, _) = pts[0], pts[1]
            if abs(x1 - x2) < 1:  # đoạn đầu đi xuống
                svg.label(x1 + 8, y1 + 17, [text], italic=True, anchor="start")
            else:
                d = 1 if x2 > x1 else -1
                svg.label(x1 + d * 24, y1 - 9, [text], italic=True)
    svg.save(name, total_w, total_h)


# --- Biểu đồ trình tự ------------------------------------------------------


def sequence(name, parts, items, spacing=None):
    """parts: (tên, là_người). items: ("m"|"r", từ, đến, chữ), ("s", ai, chữ),
    ("n", ai, chữ), ("alt", [(điều kiện, items), ...]), ("opt"|"loop", điều kiện, items)."""
    svg = Svg()
    n = len(parts)
    spacing = spacing or {3: 320, 4: 270, 5: 215, 6: 185}[n]
    left = 95
    xs = [left + i * spacing for i in range(n)]
    total_w = xs[-1] + 105
    size = 14.5
    y = 100.0

    def lines_for(a, b, text):
        return wrap(text, max(spacing * max(1, abs(b - a)) - 20, 160), size)

    def walk(seq, depth):
        nonlocal y
        for item in seq:
            kind = item[0]
            if kind in ("m", "r"):
                _, a, b, text = item
                lines = lines_for(a, b, text)
                y += 18 * len(lines) + 14
                d = 1 if xs[b] > xs[a] else -1
                svg.arrow([(xs[a], y), (xs[b] - d, y)], dash=kind == "r", open_head=kind == "r")
                svg.label((xs[a] + xs[b]) / 2, y - 7 - 18 * (len(lines) - 1), lines, size)
            elif kind == "s":
                _, a, text = item
                lines = wrap(text, spacing - 50 if a < n - 1 else 150, size)
                y += 14
                last = a == n - 1
                d = -1 if last else 1
                svg.arrow([(xs[a], y), (xs[a] + d * 30, y), (xs[a] + d * 30, y + 28),
                           (xs[a] + d, y + 28)])
                svg.label(xs[a] + d * 38, y + 12, lines, size, anchor="end" if last else "start")
                y += max(28, 18 * len(lines) + 6)
            elif kind == "n":
                _, a, text = item
                lines = wrap(text, 210, 14)
                w = max(width_of(s, 14) for s in lines) + 22
                h = 18 * len(lines) + 14
                x = min(max(xs[a] - w / 2, 8), total_w - w - 8)
                y += 12
                svg.rect(x, y, w, h, fill=NOTE, stroke=NOTE_EDGE, layer=svg.top)
                svg.block(x + w / 2, y + h / 2, lines, 14, layer=svg.top)
                y += h
            else:
                blocks = item[1] if kind == "alt" else [(item[1], item[2])]
                y += 14
                top = y
                x0, x1 = 14 + depth * 12, total_w - 14 - depth * 12
                y += 8
                for i, (cond, inner) in enumerate(blocks):
                    if i:
                        y += 12
                        svg.line([(x0, y), (x1, y)], dash=True, stroke=FRAME)
                    cx = x0 + (64 if i == 0 else 10)
                    svg.label(cx, y + (9 if i == 0 else 18), [f"[{cond}]"], 14,
                              anchor="start", italic=True)
                    y += 14
                    walk(inner, depth + 1)
                y += 16
                svg.rect(x0, top, x1 - x0, y - top, fill="none", stroke=FRAME)
                svg.body.append(
                    f'<path d="M{x0},{top}h52v16l-10,10h-42z" fill="{HEAD}" stroke="{FRAME}"/>'
                )
                svg.text(x0 + 22, top + 18, kind, 14, bold=True)

    walk(items, 0)
    total_h = y + 40
    for i, (title, actor) in enumerate(parts):
        x = xs[i]
        svg.line([(x, 76), (x, total_h - 14)], dash=True, sw=1.1, layer=svg.back)
        if actor:
            svg.body.append(
                f'<g stroke="{INK}" stroke-width="1.6" fill="none"><circle cx="{x}" cy="18" r="9"/>'
                f'<path d="M{x},27v18M{x - 14},33h28M{x},45l-12,13M{x},45l12,13"/></g>'
            )
            svg.text(x, 73, title, 15, bold=True)
        else:
            w = min(spacing - 16, 180)
            svg.rect(x - w / 2, 18, w, 52, fill=HEAD)
            svg.block(x, 44, wrap(title, w - 12, 15, True), 15, bold=True)
    svg.save(name, total_w, total_h)


# --- Biểu đồ trạng thái ----------------------------------------------------


def state(name, w, h, states, edges, starts=(), ends=()):
    """states: id -> (cx, cy, rộng, [dòng]). edges: (điểm, nhãn, (x, y), canh)."""
    svg = Svg()
    for cx, cy, bw, lines in states.values():
        bh = 24 + 20 * len(lines)
        svg.rect(cx - bw / 2, cy - bh / 2, bw, bh, fill=FILL, rx=16)
        svg.block(cx, cy, lines, 15.5, bold=True)
    for x, y in starts:
        svg.body.append(f'<circle cx="{x}" cy="{y}" r="13" fill="{INK}"/>')
    for x, y in ends:
        svg.body.append(
            f'<circle cx="{x}" cy="{y}" r="14" fill="#fff" stroke="{INK}" stroke-width="2"/>'
            f'<circle cx="{x}" cy="{y}" r="8" fill="{INK}"/>'
        )
    for pts, text, pos, anchor in edges:
        svg.arrow(pts)
        if text:
            svg.label(pos[0], pos[1], text.split("\n"), 14, anchor=anchor)
    svg.save(name, w, h)


# --- Hộp: lớp, quan hệ, kiến trúc ------------------------------------------


class Boxes:
    def __init__(self, size=14.5):
        self.svg, self.box, self.size = Svg(), {}, size

    def add(self, key, x, y, w, title, rows=(), methods=(), fill="#fff"):
        """rows: chuỗi, hoặc (trái, phải) để canh kiểu cột sang phải."""
        size, lh = self.size, self.size * 1.36
        attrs = []
        for row in rows:
            if isinstance(row, tuple):
                attrs.append(row)
            else:
                attrs += [(line, "") for line in wrap(row, w - 18, size)]
        ops = [line for m in methods for line in wrap(m, w - 18, size)]
        head = 32
        h = head
        if attrs:
            h += len(attrs) * lh + 10
        if ops:
            h += len(ops) * lh + 10
        svg = self.svg
        svg.rect(x, y, w, h, fill=fill)
        svg.rect(x, y, w, head, fill=HEAD)
        svg.text(x + w / 2, y + 21, title, 15.5, bold=True)
        yy = y + head + 3
        for left, right in attrs:
            yy += lh
            bold = left.startswith("PK")
            svg.text(x + 9, yy - 4, left, size, anchor="start", bold=bold)
            if right:
                assert width_of(left, size, bold) + width_of(right, size - 1.5) + 26 < w, (
                    f"{title}: '{left}' và '{right}' quá rộng"
                )
                svg.text(x + w - 8, yy - 4, right, size - 1.5, anchor="end", color=MUTED)
        if ops:
            if attrs:
                yy += 7
                svg.line([(x, yy), (x + w, yy)], sw=1.1)
            for op in ops:
                yy += lh
                svg.text(x + 9, yy - 3, op, size, anchor="start")
        self.box[key] = (x, y, w, h)
        return y + h

    def port(self, key, side, at):
        x, y, w, h = self.box[key]
        if side in "lr":
            yy = y + (at if at > 1 else h * at)
            return (x if side == "l" else x + w), yy
        return x + (at if at > 1 else w * at), (y if side == "t" else y + h)

    def link(self, a, sa, pa, b, sb, pb, ma="", mb="", mid=None, via=None, label="",
             arrow=False, dash=False, label_at=None):
        p, q = self.port(a, sa, pa), self.port(b, sb, pb)
        if via is not None:
            pts = [p, *via, q]
        elif sa in "lr" and sb in "lr":
            mx = mid if mid is not None else (p[0] + q[0]) / 2
            pts = [p, q] if abs(p[1] - q[1]) < 1 else [p, (mx, p[1]), (mx, q[1]), q]
        elif sa in "tb" and sb in "tb":
            my = mid if mid is not None else (p[1] + q[1]) / 2
            pts = [p, q] if abs(p[0] - q[0]) < 1 else [p, (p[0], my), (q[0], my), q]
        elif sa in "lr":
            pts = [p, (q[0], p[1]), q]
        else:
            pts = [p, (p[0], q[1]), q]
        if arrow:
            self.svg.arrow(pts, dash=dash, open_head=dash)
        else:
            self.svg.line(pts, dash=dash)
        for text, point, side in ((ma, p, sa), (mb, q, sb)):
            if text:
                x, y = point
                if side == "r":
                    self.svg.label(x + 5, y - 5, [text], 13, anchor="start", bold=True)
                elif side == "l":
                    self.svg.label(x - 5, y - 5, [text], 13, anchor="end", bold=True)
                elif side == "t":
                    self.svg.label(x + 6, y - 7, [text], 13, anchor="start", bold=True)
                else:
                    self.svg.label(x + 6, y + 15, [text], 13, anchor="start", bold=True)
        if label:
            if label_at is None:
                i = (len(pts) - 1) // 2
                label_at = ((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2 + 4)
            self.svg.label(label_at[0], label_at[1], label.split("\n"), 13.5, italic=True)

    def save(self, name, pad=14):
        w = max(x + bw for x, _, bw, _ in self.box.values()) + pad
        h = max(y + bh for _, y, _, bh in self.box.values()) + pad
        self.svg.save(name, w, h)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    (HERE / "png").mkdir(exist_ok=True)
    sys.path.insert(0, str(HERE))
    import design_data  # noqa: E402

    design_data.draw_all(sys.modules[__name__])
