from pathlib import Path
import re
import zlib

W, H = 595.28, 841.89          # A4
NAVY = (0.07, 0.16, 0.26)
BLUE = (0.16, 0.40, 0.70)
INK = (0.14, 0.19, 0.24)
SLATE = (0.36, 0.42, 0.48)
RULE = (0.84, 0.88, 0.92)
PALE = (0.95, 0.97, 0.99)
CHIP = (0.90, 0.93, 0.97)

commands = []


def clean(s):
    s = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", s)
    for token in ("**", "__", "`", "*"):
        s = s.replace(token, "")
    return s.strip().encode("ascii", "replace").decode("ascii")


def strip_fences(lines):
    out, in_fence = [], False
    for line in lines:
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append(line)
    return out


def parse_source(path):
    lines = strip_fences(path.read_text(encoding="utf-8").splitlines())
    title = clean(lines[0].lstrip("# "))
    meta = clean(lines[2])
    intro_lines, sections, name = [], {}, None
    for line in lines[3:]:
        if line.startswith("## "):
            name = clean(line[3:])
            sections[name] = []
        elif line.strip() == "---":
            break
        elif name is None and line.strip():
            intro_lines.append(clean(line))
        elif name is not None:
            sections[name].append(line)
    intro = clean(" ".join(intro_lines))

    def parse_blocks(src):
        result, para, rows = [], [], []

        def flush_para():
            if para:
                result.append(("p", clean(" ".join(x.strip() for x in para))))
                para.clear()

        def flush_rows():
            if rows:
                parsed = []
                for row in rows:
                    cells = [clean(c.strip()) for c in row.strip().strip("|").split("|")]
                    if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                        continue
                    parsed.append(cells)
                if parsed:
                    result.append(("table", parsed))
                rows.clear()

        for line in src:
            if line.startswith("|"):
                flush_para()
                rows.append(line)
            else:
                flush_rows()
                if line.startswith("- "):
                    flush_para()
                    result.append(("bullet", clean(line[2:])))
                elif not line.strip():
                    flush_para()
                elif line.startswith("### "):
                    flush_para()
                    result.append(("sub", clean(line[4:])))
                else:
                    para.append(line)
        flush_rows()
        flush_para()
        return result

    return title, meta, intro, {k: parse_blocks(v) for k, v in sections.items()}


def wrap(text, max_chars):
    words, result, line = text.split(), [], ""
    for word in words:
        test = word if not line else line + " " + word
        if len(test) <= max_chars or not line:
            line = test
        else:
            result.append(line)
            line = word
    if line:
        result.append(line)
    return result


def rgb(color, operator="rg"):
    commands.append("%.3f %.3f %.3f %s" % (*color, operator))


def txt(x, y, value, size=7.1, font="F1", color=INK):
    value = clean(value)
    value = value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    rgb(color)
    commands.append(f"BT /{font} {size:.2f} Tf 1 0 0 1 {x:.2f} {y:.2f} Tm ({value}) Tj ET")


def paragraph(x, y, value, chars, size=7.2, leading=9.2, color=INK, font="F1", indent=0):
    lines = wrap(value, chars - (1 if indent else 0))
    for line in lines:
        txt(x + indent, y, line, size, font, color)
        y -= leading
    return y


def rect(x, y, w, h, color, stroke=None, sw=0.5):
    rgb(color, "f" if stroke is None else "B" if stroke else "f")
    if stroke is not None:
        commands.append(f"{sw:.2f} w")
        rgb(stroke, "RG")
    commands.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re {'S' if stroke is None else 'B'}")
    if stroke is None:
        commands.append("f")


def draw_line(x1, y1, x2, y2, color=RULE, sw=0.5):
    rgb(color, "RG")
    commands.append(f"{sw:.2f} w")
    commands.append(f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")


def table(x, y, rows, col_width):
    n = len(rows[0])
    if n == 2:
        widths, font = [52, col_width - 52], 6.9
    elif n == 4:
        widths, font = [44, 70, 52, col_width - 166], 6.2
    else:
        widths, font = [col_width / n] * n, 6.0
    for ridx, row in enumerate(rows):
        row += [""] * (n - len(row))
        f = font if ridx == 0 else font + 0.15
        max_lines = max(len(wrap(cell, max(8, int(widths[i] / (f * 0.52))))) for i, cell in enumerate(row))
        height = max(10, max_lines * (f + 1.3) + 4)
        top = y
        bottom = y - height
        if ridx == 0:
            rect(x, bottom, col_width, height, PALE)
        else:
            rect(x, bottom, col_width, height, (1, 1, 1))
        draw_line(x, top, x + col_width, top, RULE, 0.4)
        draw_line(x, bottom, x + col_width, bottom, RULE, 0.4)
        xx = x
        for i, cell in enumerate(row):
            lines = wrap(cell, max(8, int(widths[i] / (f * 0.52))))
            yy = top - f - 1.2
            for line_txt in lines:
                txt(xx + 4, yy, line_txt, f, "F2" if ridx == 0 else "F1", NAVY if ridx == 0 else INK)
                yy -= f + 1.3
            xx += widths[i]
        # column separators
        xx = x
        for i in range(n - 1):
            xx += widths[i]
            draw_line(xx, bottom, xx, top, RULE, 0.3)
        y = bottom - 3
    return y


def factor_chips(x, y, cw):
    factors = [
        ("Trend", "EMA 20 vs EMA 50 / ATR — entry gate"),
        ("Momentum", "20-session ROC — recent price move"),
        ("Volume", "OBV change vs mean volume"),
        ("Volatility", "ATR percentile — entry capped at 90th"),
        ("GWIP", "Gap × intraday pressure (original)"),
    ]
    chip_h, gap = 24, 7
    chip_w = (cw - gap * 4) / 5
    xx = x
    for name, desc in factors:
        rect(xx, y - chip_h, chip_w, chip_h, CHIP, NAVY, 0.5)
        txt(xx + 6, y - 10, name, 6.6, "F2", NAVY)
        txt(xx + 6, y - 18, desc, 5.2, "F1", SLATE)
        xx += chip_w + gap
    return y - chip_h - 10


def draw_section(x, y, width, number, name, blocks, show_chips=False):
    rect(x, y - 16, 14, 14, NAVY)
    txt(x + 3, y - 11.5, str(number), 8, "F2", (1, 1, 1))
    txt(x + 20, y - 10.5, name, 8.6, "F2", NAVY)
    draw_line(x, y - 13.5, x + width, y - 13.5, BLUE, 0.9)
    y -= 22
    if show_chips:
        y = factor_chips(x, y, width)
    chars = int(width / (7.9 * 0.52))
    for kind, value in blocks:
        if kind == "table":
            y = table(x, y, value, width)
            y -= 2
        elif kind == "sub":
            txt(x, y, value, 7.2, "F2", BLUE)
            y -= 10
        elif kind == "bullet":
            txt(x, y, "-", 6.8, "F2", BLUE)
            y = paragraph(x + 7, y, value, chars - 2, 7.2, 8.8, INK)
            y -= 2
        else:
            y = paragraph(x, y, value, chars, 7.5, 9.6, INK)
            y -= 3
        if show_chips and kind == "table":
            pass
    return y - 4


title, meta, intro, sections = parse_source(Path("DESIGN_AND_LIMITATIONS.md"))

# ---------- Header ----------
rect(0, H - 86, W, 86, NAVY)
rect(0, H - 90, W, 4, BLUE)
txt(34, H - 30, "QuantX", 21, "F2", (1, 1, 1))
txt(34, H - 48, "Explainable Five-Factor Trading Decision System", 10.5, "F1", (0.9, 0.94, 0.98))
meta_lines = wrap(meta, 138)
my = H - 66
for line in meta_lines[:2]:
    txt(34, my, line, 6.5, "F1", (0.82, 0.88, 0.94))
    my -= 8

# ---------- Intro ----------
iy = H - 102
iy = paragraph(34, iy, intro, 130, 7.6, 9.7, INK)
body_top = iy - 14
margin, gap = 34, 16
cw = (W - margin * 2 - gap) / 2
left, right = margin, margin + cw + gap
draw_line(margin + cw + gap / 2, 46, margin + cw + gap / 2, body_top, RULE, 0.6)

# ---------- Left column ----------
design_blocks = [b for b in sections["Design"] if b[0] != "table"]
left_y = draw_section(left, body_top, cw, 1, "Design", design_blocks, show_chips=True)
left_y = draw_section(left, left_y, cw, 2, "Strategy and risk", sections["Strategy and risk"])

# ---------- Right column ----------
right_y = draw_section(right, body_top, cw, 3, "Backtest evidence", sections["Backtest evidence"])
right_y = draw_section(right, right_y, cw, 4, "Limitations and scope", sections["Limitations and deliberate scope"])
right_y = draw_section(right, right_y, cw, 5, "AI use", sections["AI use"])

if min(left_y, right_y) < 48:
    raise RuntimeError(f"Page overflow: left={left_y:.1f}, right={right_y:.1f}")

# ---------- Footer ----------
draw_line(34, 36, W - 34, 36, RULE, 0.5)
txt(34, 23, "LIVE  quantx-research.streamlit.app", 6.6, "F2", BLUE)
txt(300, 23, "SOURCE  github.com/YogitaBhandari09/QuantX", 6.6, "F2", BLUE)

stream = zlib.compress("\n".join(commands).encode("ascii"))
objs = [
    b"<< /Type /Catalog /Pages 2 0 R >>",
    b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.28 841.89] /Resources << /Font << /F1 4 0 R /F2 5 0 R /F3 6 0 R >> >> /Contents 7 0 R >>",
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Oblique /Encoding /WinAnsiEncoding >>",
    f"<< /Length {len(stream)} /Filter /FlateDecode >>\nstream\n".encode() + stream + b"\nendstream",
]
pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
offsets = [0]
for i, obj in enumerate(objs, 1):
    offsets.append(len(pdf))
    pdf.extend(f"{i} 0 obj\n".encode() + obj + b"\nendobj\n")
xref = len(pdf)
pdf.extend(f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode())
for off in offsets[1:]:
    pdf.extend(f"{off:010d} 00000 n \n".encode())
pdf.extend(f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
Path("DESIGN_AND_LIMITATIONS.pdf").write_bytes(pdf)
print(f"Wrote A4 PDF. Bottom baselines: left={left_y:.1f}, right={right_y:.1f}")
