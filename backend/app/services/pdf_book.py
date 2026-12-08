"""空白卷 / 答案册 PDF：用 Typst 排版（原生分页控制 + 答案区自适应）。

排版策略照参考 PDF：
- A4，左右 22mm、上 20mm、下 18mm 页边距
- 正文 SimSun 11pt，数学 Times New Roman，题号 SimHei 黑色
- 选择题选项一行 4 个（太长则 2 个一行）
- 解答题答案区用 `#v(1fr)` 自动撑满当前页剩余高度
- 整题（题干+选项+答案区）用 `block(breakable: false)` 锁死，放不下整块换页
"""
from __future__ import annotations

import logging
import re

import typst

from app.services.latex2typst import LatexToTypstError, latex_to_typst

logger = logging.getLogger("pdf_book")

FONT_DIRS = ["C:/Windows/Fonts"]
_PAGE = "width: 210mm, height: 297mm"
_MARGIN = "x: 22mm, top: 20mm, bottom: 18mm"

_FILL_RE = re.compile(r"_{2,}|\\_|\\underline")
_OPTION_MARK = re.compile(r"(?:^|[\s（()）：:，,])[（(]?\s*([A-D])[)）.．、]")
_OPT_SEQ = re.compile(r"(?:(?<=\n)|(?<=\s)|^)[（(]?([A-D])[)）.．、][ \t]*")

# Typst 标记里有特殊含义的字符
_TYPST_ESC = set("#$@*_`[]\\<>")


def _esc(text: str) -> str:
    """普通文本 → Typst 标记（转义特殊字符）。"""
    return "".join("\\" + c if c in _TYPST_ESC else c for c in text)


def _math(tex: str) -> str:
    """LaTeX 公式 → Typst 行内公式；转换不了就退化成文本，至少不丢内容。"""
    try:
        return "$" + latex_to_typst(tex) + "$"
    except LatexToTypstError:
        return '"' + _esc(tex) + '"'


def _md(text: str) -> str:
    """把含 $...$ 的中文题面转成 Typst 内容。"""
    # 填空横线统一成 6 个下划线（Typst 里下划线要转义）
    text = re.sub(r"(?:\s*\\?_){3,}\s*", "______", text or "")
    parts = re.split(r"(\$\$[\s\S]*?\$\$|\$[^$\n]+?\$)", text)
    out: list[str] = []
    for p in parts:
        if p.startswith("$$") and p.endswith("$$") and len(p) > 4:
            out.append(_math(p[2:-2]))
        elif p.startswith("$") and p.endswith("$") and len(p) > 2:
            out.append(_math(p[1:-1]))
        else:
            out.append(_esc(p))
    return "".join(out)


def _space_kind(content: str) -> str:
    """按题型决定留白：填空→横线，选择→题内给括号，其余（解答）→撑满剩余。"""
    c = content or ""
    if _FILL_RE.search(c):
        return "fill"
    if len(set(_OPTION_MARK.findall(c))) >= 2:
        return "choice"
    return "solve"


def _split_choice(content: str) -> tuple[str, list[tuple[str, str]]] | None:
    """把题干和 (A)(B)(C)(D) 拆开。"""
    marks = list(_OPT_SEQ.finditer(content or ""))
    if len(marks) < 2:
        return None
    letters = [m.group(1) for m in marks]
    if letters != sorted(letters) or letters[0] != "A":
        return None
    stem = (content or "")[: marks[0].start()].strip()
    opts: list[tuple[str, str]] = []
    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(content)
        opts.append((m.group(1), (content or "")[start:end].strip()))
    return stem, opts


def _render(doc: str) -> bytes:
    return typst.compile(doc.encode("utf-8"), format="pdf", font_paths=FONT_DIRS)


def _head(size: str) -> list[str]:
    return [
        f'#set page({_PAGE}, margin: ({_MARGIN}), numbering: "1")',
        f'#set text(font: ("SimSun", "Times New Roman"), size: {size}, lang: "zh")',
        "#set par(justify: false, leading: 0.62em)",
    ]


def build_blank_paper(title: str, items: list[dict]) -> bytes:
    """空白卷：整题锁死 + 解答题答案区自适应撑满剩余高度。"""
    lines = _head("11pt")
    for it in items:
        num = it.get("index") or 0
        content = it.get("content") or ""
        kind = _space_kind(content)
        split = _split_choice(content) if kind == "choice" else None

        # 解答题把 1fr 设在 block 高度上，才能吃满本页剩余空间
        extra = ", height: 8.8cm" if kind == "solve" else ""
        lines.append(f"#block(breakable: false, above: 8pt, below: 8pt{extra})[")
        if split:
            stem, opts = split
            lines.append(f'  #text(font: "SimHei")[{num}.] #h(3pt) {_md(stem)}')
            # 选项自动规划：4 个能并排就 1x4，两两能并排就 2x2，否则竖排 4x1
            def _w(t: str) -> int:
                return sum(11 if ord(c) > 0x2E80 else 6 for c in t)

            widths = [_w(t) for _, t in opts]
            line_w = 463  # A4 正文宽度 22mm 边距下的可用宽度（pt）
            if sum(widths) + 3 * 14 <= line_w:
                cols = 4
            elif max(widths[0] + widths[1], widths[2] + widths[3]) + 14 <= line_w:
                cols = 2
            else:
                cols = 1
            lines.append("  #v(2pt)")
            lines.append(
                f"  #grid(columns: ({', '.join(['1fr'] * cols)}), "
                "row-gutter: 3pt, column-gutter: 10pt,"
            )
            for letter, text in opts:
                lines.append(f"    [({letter}) #h(2pt) {_md(text)}],")
            lines.append("  )")
        else:
            lines.append(f'  #text(font: "SimHei")[{num}.] #h(3pt) {_md(content)}')

        lines.append("]")
    return _render("\n".join(lines))


def build_answer_book(title: str, items: list[dict]) -> bytes:
    """答案册：题干 + 答案 + 解析。"""
    lines = _head("10.5pt")
    for it in items:
        num = it.get("index") or 0
        content = it.get("content") or ""
        split = _split_choice(content)
        lines.append("#block(breakable: false, above: 10pt, below: 10pt)[")
        if split:
            stem, _ = split
            lines.append(f'  #text(font: "SimHei")[{num}.] #h(3pt) {_md(stem)}')
        else:
            lines.append(f'  #text(font: "SimHei")[{num}.] #h(3pt) {_md(content)}')
        lines.append("  #v(3pt)")
        lines.append(f'  #text(weight: "bold")[答案：] {_md(it.get("answer") or "（无）")}')
        analysis = it.get("analysis") or ""
        if analysis:
            lines.append("  #v(2pt)")
            lines.append(f"  {_md(analysis)}")
        lines.append("]")
    return _render("\n".join(lines))
