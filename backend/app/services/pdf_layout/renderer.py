"""把分页 + 答题空间结果渲染成 PDF。"""
from __future__ import annotations

import logging

import typst

from app.services.pdf_layout.measure import FONT_DIRS
from app.services.pdf_layout.pagination import Item, Page
from app.services.pdf_layout.template import PageSpec
from app.services.pdf_layout.text import KIND_SOLVE

logger = logging.getLogger("pdf_layout.renderer")


def _question_block(it: Item, spec: PageSpec, line_h: float) -> list[str]:
    gap = spec.question_gap
    if it.kind == KIND_SOLVE and not it.allow_break:
        # 高度 = 题干 + 答题区，内容顶部对齐，剩余即为答题空间
        height = it.fixed_h + it.answer_lines * line_h
        return [
            f"#block(breakable: false, above: {gap}pt, below: 0pt, height: {height:.2f}pt)[",
            f"  {it.body}",
            "]",
        ]
    if it.kind == KIND_SOLVE:
        # 超长单题：允许答题区跨页，先给最低行数再留白
        height = it.fixed_h + it.answer_lines * line_h
        return [
            f"#block(breakable: true, above: {gap}pt, below: 0pt, height: {height:.2f}pt)[",
            f"  {it.body}",
            "]",
        ]
    return [
        f"#block(breakable: false, above: {gap}pt, below: 0pt)[",
        f"  {it.body}",
        "]",
    ]


def render_blank_paper(pages: list[Page], spec: PageSpec, line_h: float) -> bytes:
    lines = [spec.page_setup()]
    for pno, page in enumerate(pages):
        if pno:
            lines.append("#pagebreak()")
        for it in page.items:
            lines.extend(_question_block(it, spec, line_h))
    doc = "\n".join(lines)
    return typst.compile(doc.encode("utf-8"), format="pdf", font_paths=FONT_DIRS)
