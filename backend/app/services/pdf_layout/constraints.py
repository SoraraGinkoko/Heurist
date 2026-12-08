"""布局约束校验：行数上下限、每页解答题数量、不溢出。"""
from __future__ import annotations

from app.services.pdf_layout.pagination import Item, Page
from app.services.pdf_layout.template import PageSpec
from app.services.pdf_layout.text import KIND_SOLVE


class LayoutError(AssertionError):
    """布局结果违反约束。"""


def validate_pages(pages: list[Page], spec: PageSpec, line_h: float) -> None:
    """校验所有硬约束，违反即抛 LayoutError。"""
    if not pages:
        raise LayoutError("没有任何页面")

    for pno, page in enumerate(pages, 1):
        solves = [it for it in page.items if it.kind == KIND_SOLVE]
        if len(solves) > spec.max_solve_per_page:
            raise LayoutError(f"第 {pno} 页解答题 {len(solves)} 道，超过 {spec.max_solve_per_page}")

        used = page.fixed_total
        for it in solves:
            if it.answer_lines < spec.min_lines:
                raise LayoutError(f"题 {it.index} 答题行数 {it.answer_lines} < {spec.min_lines}")
            if it.answer_lines > spec.max_lines:
                raise LayoutError(f"题 {it.index} 答题行数 {it.answer_lines} > {spec.max_lines}")
            if not it.allow_break:
                used += it.answer_lines * line_h

        if used > spec.content_height + 0.01:
            raise LayoutError(
                f"第 {pno} 页内容 {used:.1f}pt 超过可用高度 {spec.content_height:.1f}pt"
            )

    # 顺序校验
    flat = [it.index for page in pages for it in page.items]
    if flat != sorted(flat):
        raise LayoutError("题目顺序被打乱")
    if len(set(flat)) != len(flat):
        raise LayoutError("题目重复出现")


def total_solves(items: list[Item]) -> int:
    return sum(1 for it in items if it.kind == KIND_SOLVE)
