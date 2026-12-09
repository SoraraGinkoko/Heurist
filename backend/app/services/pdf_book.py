"""空白卷 / 答案册 PDF。

空白卷走 pdf_layout 的确定性排版：
真实测量题目高度 → 顺序分页（每页最多 3 道解答题）→ 等权重水位法分配答题行数 → 渲染。
答案册内容高度不定，直接流式排版。
"""
from __future__ import annotations

import logging

import typst

from app.services.pdf_layout import Item, PageSpec, paginate, render_blank_paper, validate_pages
from app.services.pdf_layout.measure import FONT_DIRS, answer_line_height, measure_heights
from app.services.pdf_layout.text import (
    KIND_CHOICE,
    esc,  # noqa: F401  (兼容外部引用)
    md,
    md_flow,
    option_columns,
    space_kind,
    split_choice,
)

logger = logging.getLogger("pdf_book")

__all__ = ["build_blank_paper", "build_answer_book", "PageSpec"]


def _question_body(index: int, content: str, spec: PageSpec) -> tuple[str, str]:
    """生成一题的 Typst 正文（题干 + 选项），返回 (body, kind)。"""
    kind = space_kind(content)
    split = split_choice(content) if kind == KIND_CHOICE else None
    num = f'#text(font: "{spec.number_font}")[{index}.] #h(3pt) '

    if split:
        stem, opts = split
        cols = option_columns(opts, spec.content_width)
        cells = "\n".join(f"    [({letter}) #h(2pt) {md(text)}]," for letter, text in opts)
        return (
            f"{num}{md(stem)}\n"
            f"  #v({spec.option_gap}pt)\n"
            f"  #grid(columns: ({', '.join(['1fr'] * cols)}), "
            f"row-gutter: {spec.option_row_gap}pt, "
            f"column-gutter: 10pt,\n{cells}\n  )",
            kind,
        )
    return f"{num}{md(content)}", kind


def build_blank_paper(title: str, items: list[dict], spec: PageSpec | None = None) -> bytes:
    """空白卷：动态答题空间。"""
    spec = spec or PageSpec()
    line_h = answer_line_height()

    built: list[Item] = []
    for it in items:
        index = it.get("index") or 0
        body, kind = _question_body(index, it.get("content") or "", spec)
        built.append(Item(index=index, body=body, kind=kind))

    heights = measure_heights([b.body for b in built])
    for b, h in zip(built, heights):
        b.fixed_h = h

    pages = paginate(built, spec, line_h)
    validate_pages(pages, spec, line_h)
    logger.info("空白卷排版：%d 题 → %d 页，行高 %.2fpt", len(built), len(pages), line_h)
    return render_blank_paper(pages, spec, line_h)


def _head(size: str) -> list[str]:
    spec = PageSpec()
    return [
        f"#set page(width: {spec.width}pt, height: {spec.height}pt, "
        f"margin: (x: {spec.margin_x}pt, top: {spec.margin_top}pt, "
        f'bottom: {spec.margin_bottom}pt), numbering: "1")',
        f'#set text(font: ("{spec.body_fonts[0]}", "{spec.body_fonts[1]}"), '
        f'size: {size}, lang: "zh")',
        "#set par(justify: false, leading: 0.62em)",
    ]


def build_answer_book(title: str, items: list[dict]) -> bytes:
    """答案册：题号+题干 / 答案 / 解析，按人类阅读习惯排版。"""
    spec = PageSpec()
    lines = [
        f"#set page(width: {spec.width}pt, height: {spec.height}pt, "
        f"margin: (x: {spec.margin_x}pt, top: {spec.margin_top}pt, "
        f'bottom: {spec.margin_bottom}pt), numbering: "1")',
        f'#set text(font: ("{spec.body_fonts[0]}", "{spec.body_fonts[1]}"), '
        f'size: 10.5pt, lang: "zh")',
        "#set par(justify: false, leading: 0.75em)",
        "#set block(spacing: 0pt)",
    ]

    for i, it in enumerate(items):
        num = it.get("index") or 0
        content = it.get("content") or ""
        answer = it.get("answer") or "（无）"
        analysis = it.get("analysis") or ""

        if i:
            lines.append("#v(12pt)")
            lines.append("#line(length: 100%, stroke: 0.6pt + luma(200))")
            lines.append("#v(10pt)")

        # 题号 + 题干（整块不拆）
        lines.append("#block(breakable: false)[")
        lines.append(
            f'  #text(font: "{spec.number_font}", weight: "bold")[{num}.] '
            f"#h(4pt) {md_flow(content)}"
        )
        lines.append("]")

        # 答案 + 解析（长解析可跨页）
        lines.append("#block(breakable: true, above: 7pt)[")
        lines.append(f'  #text(weight: "bold")[答案：] {md_flow(answer)}')
        if analysis:
            lines.append("  #v(5pt)")
            lines.append('  #text(weight: "bold")[解析：]')
            lines.append("  #block(breakable: true, above: 3pt, inset: (left: 2em))[")
            lines.append("    #set par(first-line-indent: 1em)")
            lines.append(f"    {md_flow(analysis)}")
            lines.append("  ]")
        lines.append("]")

    doc = "\n".join(lines)
    return typst.compile(doc.encode("utf-8"), format="pdf", font_paths=FONT_DIRS)