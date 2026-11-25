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

_INLINE = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$", re.S)

CSS = """
@font-face { font-family: "cjk"; src: url("simhei.ttf"); }
body { font-family: "cjk", sans-serif; font-size: 10.5pt; line-height: 1.6; color: #222; }
h1 { font-size: 20pt; text-align: center; margin: 0 0 8px 0; }
h2 { font-size: 12pt; margin: 14px 0 6px 0; color: #1f4e79; }
p { margin: 3px 0; }
.center { text-align: center; color: #666; font-size: 9pt; }
table.q { width: 100%; border-collapse: collapse; table-layout: fixed; }
table.q td { border-bottom: 1px solid #eee; padding: 4px 6px; vertical-align: top; width: 50%; word-wrap: break-word; overflow-wrap: anywhere; }
.no { color: #999; width: 40px; }
.src { color: #999; font-size: 8.5pt; }
img { vertical-align: middle; }
.item { margin-bottom: 10px; }
"""


def _prep(latex: str) -> str:
    """把常见简写补全，便于渲染。"""
    t = re.sub(r"\\([dt]?)frac(\d)(\d)", r"\\\1frac{\2}{\3}", latex)
    return t


_CJK = re.compile(r"[\u4e00-\u9fff]")


def _math_img(latex: str) -> str | None:
    """把一段 LaTeX 渲染成 base64 PNG，失败或含中文返回 None。"""
    if _CJK.search(latex):
        return None
    latex = _prep(latex)
    key = (latex, 14)
    if key in _MATH_CACHE:
        return _MATH_CACHE[key]
    try:
        fig = plt.figure(figsize=(0.1, 0.1))
        fig.text(0, 0, f"${latex}$", fontsize=14)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", transparent=True, bbox_inches="tight", pad_inches=0.02, dpi=100)
        plt.close(fig)
        b64 = base64.b64encode(buf.getvalue()).decode()
        html_img = f'<img src="data:image/png;base64,{b64}" style="height:1.25em;"/>'
        _MATH_CACHE[key] = html_img
        return html_img
    except Exception:  # noqa: BLE001
        plt.close("all")
        _MATH_CACHE[key] = None
        return None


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
    if "$" not in text and re.search(r"\\[a-zA-Z]", text) and not _CJK.search(text):
        img = _math_img(text)
        return img if img else html.escape(_fallback(text))
    out: list[str] = []
    pos = 0
    for m in _INLINE.finditer(text):
        out.append(html.escape(text[pos : m.start()]))
        display, inline = m.group(1), m.group(2)
        latex = display if display is not None else inline
        img = _math_img(latex)
        if img:
            out.append(img)
        else:
            out.append(html.escape(_fallback(latex)))
        pos = m.end()
    out.append(html.escape(text[pos:]))
    return "".join(out)


def build_answer_book(title: str, entries: list[dict]) -> bytes:
    """entries: [{index, content, answer, analysis, source}]，按试卷顺序。"""

    # 首页：答案速查
    def quick_cell(e: dict) -> str:
        ans = rich(e.get("answer")) or '<span class="src">（无）</span>'
        return f'<td><span class="no">{e["index"]}.</span> {ans}</td>'

    grid_rows = []
    per_row = 2
    for i in range(0, len(entries), per_row):
        cells = "".join(quick_cell(e) for e in entries[i : i + per_row])
        grid_rows.append(f"<tr>{cells}</tr>")

    detail_blocks = []
    for e in entries:
        detail_blocks.append(
            f'<div class="item">'
            f"<h2>第 {e['index']} 题</h2>"
            f"<p><b>题目：</b>{rich(e.get('content'))}</p>"
            f"<p><b>答案：</b>{rich(e.get('answer')) or '（无）'}</p>"
            f"<p><b>解析：</b>{rich(e.get('analysis')) or '（无）'}</p>"
            f'<p class="src">来源：{e.get("source_label") or e.get("source") or ""}</p>'
            f"</div>"
        )

    page1 = (
        f"<h1>{html.escape(title)}</h1>"
        f'<p class="center">答案速查（共 {len(entries)} 题）</p>'
        f'<table class="q">{"".join(grid_rows)}</table>'
    )
    page2 = '<h1>详细解析</h1>' + "".join(detail_blocks)

    html_doc = f"<html><body>{page1}<br/><br/>{page2}</body></html>"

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
