"""按原始顺序分页：每页最多 3 道解答题，解答题至少保留 min_lines 行答题空间。"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.services.pdf_layout.answer_space import allocate_lines
from app.services.pdf_layout.template import PageSpec
from app.services.pdf_layout.text import KIND_SOLVE


@dataclass
class Item:
    """一道题。body 是 Typst 正文（题干 + 选项），不含答题区。"""

    index: int
    body: str
    kind: str
    fixed_h: float = 0.0
    answer_lines: int = 0
    allow_break: bool = False  # 题干+最低答题区超过整页时允许答题区跨页


@dataclass
class Page:
    items: list[Item] = field(default_factory=list)
    fixed_total: float = 0.0  # 固定内容高度（题干+客观题+间距）
    solve_count: int = 0
    available_lines: int = 0

    @property
    def solve_items(self) -> list[Item]:
        return [it for it in self.items if it.kind == KIND_SOLVE]


def paginate(items: list[Item], spec: PageSpec, line_h: float) -> list[Page]:
    """顺序分页。返回每页的题目列表（顺序与输入一致）。"""
    usable = spec.content_height
    gap = spec.question_gap
    min_answer = spec.min_lines * line_h

    pages: list[Page] = []
    cur = Page()
    cur_h = 0.0

    def close() -> None:
        nonlocal cur, cur_h
        if cur.items:
            pages.append(cur)
        cur = Page()
        cur_h = 0.0

    for it in items:
        is_solve = it.kind == KIND_SOLVE
        need = it.fixed_h + (gap if cur.items else 0.0) + (min_answer if is_solve else 0.0)

        too_many_solves = is_solve and cur.solve_count >= spec.max_solve_per_page
        no_room = cur_h + need > usable

        if cur.items and (too_many_solves or no_room):
            close()

        if is_solve and not cur.items and it.fixed_h + min_answer > usable:
            # 单题超过整页：允许答题区跨页（题目本身不缩）
            it.allow_break = True

        if cur.items:
            cur_h += gap
        cur.items.append(it)
        cur_h += it.fixed_h + (min_answer if is_solve else 0.0)
        cur.fixed_total += it.fixed_h + (gap if len(cur.items) > 1 else 0.0)
        if is_solve:
            cur.solve_count += 1

    close()

    # 每页分配答题行数
    for page in pages:
        n = page.solve_count
        if n == 0:
            continue
        remaining_pt = usable - page.fixed_total
        if remaining_pt < 0:
            remaining_pt = 0.0
        available_lines = int(remaining_pt // line_h)
        page.available_lines = available_lines
        allocated = allocate_lines(
            n,
            available_lines,
            spec.min_lines,
            spec.preferred_lines,
            spec.max_lines,
        )
        for it, lines in zip(page.solve_items, allocated):
            it.answer_lines = lines
    return pages
