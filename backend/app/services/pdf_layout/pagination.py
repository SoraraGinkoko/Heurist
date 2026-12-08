"""按原始顺序分页：每页最多 3 道解答题，解答题至少保留 min_lines 行答题空间。

分页完成后做一次「尾页平衡」：若某页只剩 1 道解答题、且前一页末尾也是解答题，
则从前一页挪一道过来，避免出现「一页只有一道题、大半张纸空着」。
"""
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

    def used_height(self, line_h: float) -> float:
        return self.fixed_total + sum(it.answer_lines * line_h for it in self.solve_items)


def _restat(page: Page, spec: PageSpec, line_h: float) -> None:
    """重算固定高度、解答题数量，并重新分配答题行数。"""
    fixed = 0.0
    solves = 0
    for i, it in enumerate(page.items):
        fixed += it.fixed_h + (spec.question_gap if i else 0.0)
        if it.kind == KIND_SOLVE:
            solves += 1
    page.fixed_total = fixed
    page.solve_count = solves
    page.available_lines = int(max(0.0, spec.content_height - fixed) // line_h)
    for it in page.items:
        it.answer_lines = 0
    if solves:
        allocated = allocate_lines(
            solves,
            page.available_lines,
            spec.min_lines,
            spec.preferred_lines,
            spec.max_lines,
        )
        for it, lines in zip(page.solve_items, allocated):
            it.answer_lines = lines


def _fits(page: Page, spec: PageSpec, line_h: float) -> bool:
    if any(it.answer_lines < spec.min_lines for it in page.solve_items):
        return False
    if any(it.answer_lines > spec.max_lines for it in page.solve_items):
        return False
    if page.solve_count > spec.max_solve_per_page:
        return False
    return page.used_height(line_h) <= spec.content_height + 0.01


def _rebalance(pages: list[Page], spec: PageSpec, line_h: float) -> None:
    """尾页平衡：一页只有 1 道解答题、且前一页末尾也是解答题时，挪一道过来。"""
    for i in range(1, len(pages)):
        cur, prev = pages[i], pages[i - 1]
        if len(cur.items) != 1 or cur.items[0].kind != KIND_SOLVE:
            continue
        if not prev.items or prev.items[-1].kind != KIND_SOLVE:
            continue
        # 前一页至少 3 道题才挪，否则只是把「一题页」往前挪
        if len(prev.items) < 3:
            continue

        moved = prev.items.pop()
        cur.items.insert(0, moved)
        _restat(prev, spec, line_h)
        _restat(cur, spec, line_h)
        if _fits(prev, spec, line_h) and _fits(cur, spec, line_h):
            continue  # 平衡成功
        # 放不下就回滚
        cur.items.pop(0)
        prev.items.append(moved)
        _restat(prev, spec, line_h)
        _restat(cur, spec, line_h)


def paginate(items: list[Item], spec: PageSpec, line_h: float) -> list[Page]:
    """顺序分页 + 答题行数分配 + 尾页平衡。返回每页题目（顺序与输入一致）。"""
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

        cur.items.append(it)
        cur_h += (gap if len(cur.items) > 1 else 0.0) + it.fixed_h
        cur_h += min_answer if is_solve else 0.0
        if is_solve:
            cur.solve_count += 1

    close()

    for page in pages:
        _restat(page, spec, line_h)
    _rebalance(pages, spec, line_h)
    return pages
