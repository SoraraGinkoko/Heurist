"""生成「答案册」PDF：首页答案速查 + 逐题详细解析。公式用 matplotlib 渲染成图片内嵌。"""
import base64
import html
import io
import logging
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pymupdf  # noqa: E402

logger = logging.getLogger("pdfbook")

_MATH_CACHE: dict[tuple[str, int], str | None] = {}

# 中文字体：直接用 Windows 自带 SimHei（Story 的 archive 解析目录）
_FONT_DIR = "C:/Windows/Fonts"

_INLINE = re.compile(r"\$\$(.+?)\$\$|\\\[(.+?)\\\]|\$(.+?)\$|\\\((.+?)\\\)", re.S)

CSS = """
@font-face { font-family: "cjk"; src: url("simsun.ttc"); }
body { font-family: "cjk", sans-serif; font-size: 10.5pt; line-height: 1.6; color: #222; }
h1 { font-size: 20pt; text-align: center; margin: 0 0 8px 0; }
h2 { font-size: 12pt; margin: 14px 0 6px 0; color: #1f4e79; }
p { margin: 3px 0; }
p.qa { margin: 2px 0; }
table.q td.long { background: #fafafa; }
.stem { background: #f4f6f9; border-left: 3px solid #4a7dbd; padding: 6px 8px; margin: 6px 0 4px 0; }
.stemlabel { color: #4a7dbd; font-weight: bold; margin-right: 8px; }
.center { text-align: center; color: #666; font-size: 9pt; }
table.q { width: 100%; border-collapse: collapse; table-layout: fixed; }
table.q td { border-bottom: 1px solid #eee; padding: 4px 6px; vertical-align: top; width: 50%; word-wrap: break-word; overflow-wrap: anywhere; }
.no { color: #999; width: 40px; }
.src { color: #999; font-size: 8.5pt; }
img { vertical-align: middle; }
.item { margin-bottom: 10px; }
.ana { white-space: pre-wrap; line-height: 1.75; }
.stem { white-space: pre-wrap; }
"""


def _cases_to_substack(latex: str) -> str:
    """把 \\begin{cases}...\\end{cases} 转成 mathtext 支持的 \\left\\{\\substack{..}\\right.。"""

    def repl(m: re.Match) -> str:
        rows = [r.strip() for r in m.group(1).split(r"\\") if r.strip()]
        parsed: list[tuple[str, str]] = []
        for row in rows:
            parts = [p.strip() for p in row.split("&")]
            expr = parts[0] if parts else ""
            cond = " ".join(p for p in parts[1:] if p)
            parsed.append((expr, cond))
        # mathtext 只有 \substack（每行居中）：把较短的表达式补空格补到同宽，
        # 这样第一列（表达式）和后面的条件列都能左对齐。
        # 宽度用真实渲染结果量（_render_png 返回 100dpi 像素数 = pt），
        # 一个 \ 控制空格约 2.3pt。
        widths = []
        for expr, _ in parsed:
            r = _render_png(_prep(expr))
            widths.append(float(r[1]) if r else _est_width(expr))
        maxw = max(widths) if widths else 0.0
        out = []
        for (expr, cond), w in zip(parsed, widths):
            pad = r"\quad " * max(0, round((maxw - w) / 5.0))
            out.append(f"{expr}{pad}" + (rf"\ {cond}" if cond else ""))
        return r"\left\{\substack{" + r" \\ ".join(out) + r"}\right."

    return re.sub(r"\\begin\{cases\}([\s\S]*?)\\end\{cases\}", repl, latex)


def _prep(latex: str) -> str:
    """把常见简写补全、去掉 mathtext 不支持的排版命令。"""
    t = re.sub(r"\\(displaystyle|textstyle|scriptstyle|scriptscriptstyle)", "", latex)
    # mathtext 只认 \geq/\leq/\neq，统一别名
    t = re.sub(r"\\geqslant|\\ge(?![a-zA-Z])", r"\\geq", t)
    t = re.sub(r"\\leqslant|\\le(?![a-zA-Z])", r"\\leq", t)
    t = re.sub(r"\\ne(?![a-zA-Z])", r"\\neq", t)
    t = _cases_to_substack(t)
    # \bigg| \Big| \big| 等 → 普通竖线（mathtext 不支持可变大小的竖线）
    t = re.sub(r"\\(?:bigg|Bigg|big|Big)\|", "|", t)
    # mathtext 在复杂表达式里不支持 \underline{...}：空白型换成下划线字符，其余去掉下划线
    t = re.sub(r"\\underline\{\s*(?:\\quad|\\;|\\,|\\ |~|\\hspace\{[^{}]*\})\s*\}", r"\\_\\_\\_", t)
    t = re.sub(r"\\underline\{(.+?)\}", r"\1", t)
    t = re.sub(r"\\([dt]?)frac(\d)(\d)", r"\\\1frac{\2}{\3}", t)
    return t


_CJK = re.compile(r"[\u4e00-\u9fff]")


_MATH_SIZE = 7
_MATH_DPI = 300          # 高分辨率渲染（打印清晰，约 300dpi 足够）
_MATH_BASE_DPI = 100     # 显示尺寸按 100dpi 时的像素数（px = pt）


def _render_png(latex: str) -> tuple[bytes, int, int] | None:
    """渲染一段 LaTeX 为高分辨率透明 PNG；返回 (png, 显示宽, 显示高)。"""
    try:
        fig = plt.figure(figsize=(0.1, 0.1))
        fig.text(0, 0, f"${latex}$", fontsize=_MATH_SIZE)
        buf = io.BytesIO()
        fig.savefig(
            buf, format="png", transparent=True, bbox_inches="tight", pad_inches=0.02, dpi=_MATH_DPI
        )
        plt.close(fig)
        from PIL import Image

        im = Image.open(io.BytesIO(buf.getvalue()))
        scale = _MATH_BASE_DPI / _MATH_DPI
        return buf.getvalue(), max(1, round(im.width * scale)), max(1, round(im.height * scale))
    except Exception:  # noqa: BLE001
        plt.close("all")
        return None


def _img_tag(png: bytes, w: int, h: int) -> str:
    return (
        '<img src="data:image/png;base64,'
        + base64.b64encode(png).decode()
        + f'" style="width:{w}px;height:{h}px;vertical-align:middle;"/>'
    )


def _math_img(latex: str) -> str | None:
    """把一段 LaTeX 渲染成 base64 PNG，失败或含中文返回 None。"""
    if _CJK.search(latex):
        return None
    key = (latex, _MATH_SIZE)
    if key in _MATH_CACHE:
        return _MATH_CACHE[key]

    # 分段函数：把「f(x) =」前缀和 cases 分开渲染，再垂直居中拼成一张图
    m = re.search(r"\\begin\{cases\}", latex)
    if m and latex[: m.start()].strip():
        prefix = _render_png(_prep(latex[: m.start()]))
        cases = _render_png(_prep(latex[m.start():]))
        if prefix and cases:
            from PIL import Image

            a = Image.open(io.BytesIO(prefix[0])).convert("RGBA")
            b = Image.open(io.BytesIO(cases[0])).convert("RGBA")
            h = max(a.height, b.height)
            canvas = Image.new("RGBA", (a.width + b.width, h), (0, 0, 0, 0))
            canvas.paste(a, (0, (h - a.height) // 2))
            canvas.paste(b, (a.width, (h - b.height) // 2))
            out = io.BytesIO()
            canvas.save(out, format="PNG")
            scale = _MATH_BASE_DPI / _MATH_DPI
            html_img = _img_tag(
                out.getvalue(),
                max(1, round((a.width + b.width) * scale)),
                max(1, round(h * scale)),
            )
            _MATH_CACHE[key] = html_img
            return html_img

    png = _render_png(_prep(latex))
    if png is None:
        _MATH_CACHE[key] = None
        return None
    html_img = _img_tag(*png)
    _MATH_CACHE[key] = html_img
    return html_img


_SUBS = [
    ("\\leq", "≤"),
    ("\\geq", "≥"),
    ("\\neq", "≠"),
    ("\\left", ""),
    ("\\right", ""),
    ("\\displaystyle", ""),
    ("\\,", " "),
    ("\\;", " "),
    ("\\cdot", "·"),
    ("\\times", "×"),
    ("\\infty", "∞"),
    ("\\pi", "π"),
    ("\\to", "→"),
    ("\\in", "∈"),
    ("\\sum", "Σ"),
    ("\\ln", "ln"),
    ("\\sin", "sin"),
    ("\\cos", "cos"),
    ("\\tan", "tan"),
    ("\\arctan", "arctan"),
]


def _fallback(latex: str) -> str:
    """mathtext 渲染失败时的可读文本近似。"""
    t = _prep(latex)
    for _ in range(3):
        t = re.sub(r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}", r"(\1)/(\2)", t)
    t = re.sub(r"\\sqrt\{([^{}]*)\}", r"√(\1)", t)
    t = re.sub(r"\\begin\{[^}]*\}(\{[^}]*\})?", " ", t)
    t = re.sub(r"\\end\{[^}]*\}", " ", t)
    t = t.replace("\\\\", " ; ").replace("&", ", ")
    for a, b in _SUBS:
        t = t.replace(a, b)
    t = re.sub(r"\\[a-zA-Z]+", "", t)
    return re.sub(r"\s+", " ", t).strip()


def rich(text: str | None) -> str:
    """带 $...$ 的文本 -> HTML（公式转图片）。没有 $ 但明显是 LaTeX 的，整体当公式。"""
    if not text:
        return ""
    # 去掉 Markdown 粗体/标题标记（LLM 输出里常见）
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
    if "$" not in text and re.search(r"\\[a-zA-Z]", text) and not _CJK.search(text):
        img = _math_img(text)
        return img if img else html.escape(_fallback(text))
    out: list[str] = []
    pos = 0
    for m in _INLINE.finditer(text):
        out.append(html.escape(text[pos : m.start()].replace("\\_", "_")))
        latex = m.group(1) or m.group(2) or m.group(3) or m.group(4) or ""
        img = _math_img(latex)
        if img:
            out.append(img)
        else:
            out.append(html.escape(_fallback(latex)))
        pos = m.end()
    out.append(html.escape(text[pos:].replace("\\_", "_")))
    return "".join(out)


def _answer_html(e: dict) -> str:
    return rich(e.get("answer")) or '<span class="src">（无）</span>'


def _quick_section(entries: list[dict], layout: str) -> str:
    """答案速查的排布；题号顺序保持不变。"""
    if layout == "list":
        return "".join(
            f'<p class="qa"><span class="no">{e["index"]}.</span> {_answer_html(e)}</p>'
            for e in entries
        )

    if layout in ("cols2", "cols3"):
        cols = 2 if layout == "cols2" else 3
        trs = []
        for i in range(0, len(entries), cols):
            row = entries[i : i + cols]
            cells = "".join(
                f'<td><span class="no">{e["index"]}.</span> {_answer_html(e)}</td>' for e in row
            )
            cells += "<td></td>" * (cols - len(row))
            trs.append(f"<tr>{cells}</tr>")
        return f'<table class="q"><tbody>{"".join(trs)}</tbody></table>'

    # adaptive：短/中答案 5 列，长答案独占整行
    GRID = 15

    def is_long(e: dict) -> bool:
        return len((e.get("answer") or "").strip()) > 24

    rows: list[tuple[int, list[dict]]] = []
    cur: list[dict] = []
    for e in entries:
        if is_long(e):
            if cur:
                rows.append((5, cur))
                cur = []
            rows.append((0, [e]))
        else:
            cur.append(e)
            if len(cur) == 5:
                rows.append((5, cur))
                cur = []
    if cur:
        rows.append((5, cur))

    trs = []
    for cap, row in rows:
        if cap == 0:
            e = row[0]
            trs.append(
                f'<tr><td colspan="{GRID}" class="long">'
                f'<span class="no">{e["index"]}.</span> {_answer_html(e)}</td></tr>'
            )
            continue
        span = GRID // cap
        cells = "".join(
            f'<td colspan="{span}"><span class="no">{e["index"]}.</span> {_answer_html(e)}</td>'
            for e in row
        )
        cells += f'<td colspan="{span}"></td>' * (cap - len(row))
        trs.append(f"<tr>{cells}</tr>")
    return f'<table class="q"><tbody>{"".join(trs)}</tbody></table>'


def build_answer_book(
    title: str, entries: list[dict], layout: str = "adaptive", details: bool = True
) -> bytes:
    """entries: [{index, content, answer, analysis, source}]，按试卷顺序。"""

    detail_blocks = []
    for e in entries:
        detail_blocks.append(
            f'<div class="item">'
            f'<div class="stem"><span class="stemlabel">第 {e["index"]} 题</span>{rich(e.get("content")) or "（题干缺失）"}</div>'
            f"<p><b>答案：</b>{rich(e.get('answer')) or '（无）'}</p>"
            f'<div class="ana"><b>解析：</b>{rich(e.get("analysis")) or "（无）"}</div>'
            f'<p class="src">来源：{e.get("source_label") or e.get("source") or ""}</p>'
            f"</div>"
        )

    page1 = (
        f"<h1>{html.escape(title)}</h1>"
        f'<p class="center">答案速查（共 {len(entries)} 题）</p>'
        f"{_quick_section(entries, layout)}"
    )
    detail_html = ('<br/><br/><h1>详细解析</h1>' + "".join(detail_blocks)) if details else ""

    html_doc = f"<html><body>{page1}{detail_html}</body></html>"

    story = pymupdf.Story(html_doc, user_css=CSS, archive=_FONT_DIR)
    out = io.BytesIO()
    writer = pymupdf.DocumentWriter(out)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)
    more = 1
    while more:
        page = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(page)
        writer.end_page()
    writer.close()

    # 字体子集化，显著减小体积
    doc = pymupdf.open(stream=out.getvalue(), filetype="pdf")
    try:
        doc.subset_fonts()
    except Exception:  # noqa: BLE001
        logger.exception("字体子集化失败")
    return doc.tobytes()


# ---------- 空白卷（练习卷，只含题干 + 答题空间） ----------

_BLANK_CSS = """
@font-face { font-family: "cjk"; src: url("simsun.ttc"); }
body { font-family: "cjk", sans-serif; font-size: 10pt; line-height: 1.55; color: #222; }
h1 { font-size: 16pt; text-align: center; margin: 0 0 4px 0; }
.center { text-align: center; color: #666; font-size: 9pt; margin-bottom: 8px; }
.bq { margin: 0 0 8px 0; break-inside: avoid; }
.bno { color: #1f4e79; font-weight: bold; margin-bottom: 3px; }
.qtext { white-space: pre-wrap; }
.fill { border-bottom: 1px solid #999; margin: 8px 0 2px 0; }
.gap { line-height: 2; }
.opts { width: 100%; border-collapse: collapse; margin: 1px 0 2px 1.2em; }
.opts td { padding: 0 10px 0 0; vertical-align: top; }
.opt { margin-left: 1.2em; }
p { margin: 0; }
"""

_FILL_RE = re.compile(r"_{2,}|\\_")
_CHOICE_RE = re.compile(r"[（(]\s*[A-D]\s*[)）]")
# 选择题判定：题干里出现 A./B./C./D. 这类选项标记（至少两个不同选项）
_OPTION_MARK = re.compile(r"(?:^|[\s（()）：:，,])[（(]?\s*([A-D])[)）.．、]")




# 选项拆分与宽度估算
_OPT_SEQ = re.compile(r"(?:(?<=\n)|(?<=\s)|^)[（(]?([A-D])[)）.．、][ \t]*")
_CONTENT_W = 520.0  # A4 去掉左右页边距后的可用宽度（pt）


def _split_choice(content: str) -> tuple[str, list[tuple[str, str]]] | None:
    ms = list(_OPT_SEQ.finditer(content or ""))
    if len({m.group(1) for m in ms}) < 2:
        return None
    stem = content[: ms[0].start()].strip()
    opts: list[tuple[str, str]] = []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(content)
        opts.append((m.group(1), content[m.end() : end].strip()))
    return stem, opts


def _est_width(md: str) -> float:
    """粗估一段（含 LaTeX）渲染宽度，用于决定一行放几个选项。"""
    w = 0.0
    i = 0
    while i < len(md):
        if md[i] == "$":
            j = md.find("$", i + 1)
            if j > i:
                w += len(md[i + 1 : j]) * 5.0
                i = j + 1
                continue
        w += 10.0 if ord(md[i]) > 0x2E80 else 5.0
        i += 1
    return w


def _choice_html(content: str, num: int) -> str | None:
    split = _split_choice(content)
    if split is None:
        return None
    stem, opts = split
    stem_html = f'<div class="qtext">{num}. {rich(stem)}</div>' if stem else ""
    # 含公式的选项：表格单元格里图文基线对不齐（pymupdf Story 限制），改用每个选项一行
    if any("$" in t for _, t in opts):
        lines = "".join(
            f'<div class="qtext opt">{letter}. {rich(text)}</div>' for letter, text in opts
        )
        return stem_html + lines
    widths = [_est_width(t) + 16 for _, t in opts]  # +16 给「A. 」前缀和间距
    if max(widths) <= _CONTENT_W / 4:
        cols = 4
    elif max(widths) <= _CONTENT_W / 2:
        cols = 2
    else:
        cols = 1
    rows = []
    for i in range(0, len(opts), cols):
        chunk = opts[i : i + cols]
        cells = "".join(f'<td>{letter}. {rich(text)}</td>' for letter, text in chunk)
        rows.append(f"<tr>{cells}</tr>")
    return f'{stem_html}<table class="opts">{"".join(rows)}</table>'


def _space_kind(content: str) -> str:
    """按题型决定留白：填空→横线，选择→几乎不留，其余（解答）→ 大方框。"""
    c = content or ""
    if _FILL_RE.search(c):
        return "fill"
    if len(set(_OPTION_MARK.findall(c))) >= 2:
        return "choice"
    if _CHOICE_RE.search(c):
        return "choice"
    return "solve"


def build_blank_paper(title: str, items: list[dict]) -> bytes:
    """items: [{index, content}]；生成只含题干、按题型留答题空的空白卷。"""
    blocks = []
    for it in items:
        content = it.get("content") or ""
        num = it["index"]
        kind = _space_kind(content)
        if kind == "choice":
            body = _choice_html(content, num) or f'<div class="qtext">{num}. {rich(content) or ""}</div>'
            space = ""
        elif kind == "fill":
            # 填空题不加横线（题干里已有下划线）
            body = f'<div class="qtext">{num}. {rich(content) or ""}</div>'
            space = ""
        else:
            body = f'<div class="qtext">{num}. {rich(content) or ""}</div>'
            # 约 1/5 页的答题空
            space = '<p class="gap">&nbsp;</p>' * 4
        blocks.append(f'<div class="bq">{body or ""}{space}</div>')

    html_doc = (
        f"<html><body><h1>{html.escape(title)}</h1>"
        f'<p class="center">空白卷（共 {len(items)} 题）</p>' + "".join(blocks) + "</body></html>"
    )

    story = pymupdf.Story(html_doc, user_css=_BLANK_CSS, archive=_FONT_DIR)
    out = io.BytesIO()
    writer = pymupdf.DocumentWriter(out)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (36, 36, -36, -36)
    more = 1
    while more:
        page = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(page)
        writer.end_page()
    writer.close()

    doc = pymupdf.open(stream=out.getvalue(), filetype="pdf")
    try:
        doc.subset_fonts()
    except Exception:  # noqa: BLE001
        pass
    return doc.tobytes()