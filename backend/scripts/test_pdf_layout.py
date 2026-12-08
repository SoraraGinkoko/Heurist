"""pdf_layout 排版模块的自动化测试（覆盖需求里的 12 个场景）。

用法：backend/.venv/Scripts/python.exe backend/scripts/test_pdf_layout.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.pdf_layout import (  # noqa: E402
    Item,
    PageSpec,
    allocate_lines,
    paginate,
    validate_pages,
)
from app.services.pdf_layout.text import KIND_CHOICE, KIND_FILL, KIND_SOLVE  # noqa: E402

SPEC = PageSpec()
H = SPEC.content_height
LH = 17.82  # 测试用固定行高
GAP = SPEC.question_gap
FAILS: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    if cond:
        print(f"PASS  {name}")
    else:
        print(f"FAIL  {name}  {detail}")
        FAILS.append(name)


def mk(index: int, kind: str, fixed_h: float) -> Item:
    return Item(index=index, body=f"[第{index}题]", kind=kind, fixed_h=fixed_h)


def run(items: list[Item]):
    pages = paginate(items, SPEC, LH)
    validate_pages(pages, SPEC, LH)
    return pages


# 1. 一页没有解答题
obj_items = [mk(i, KIND_CHOICE, 60.0) for i in range(1, 6)]
pages = run(obj_items)
check("1 无解答题：单页", len(pages) == 1 and pages[0].solve_count == 0, str(len(pages)))

# 2. 一页一道解答题
one = [mk(1, KIND_SOLVE, 80.0)]
pages = run(one)
lines = pages[0].solve_items[0].answer_lines
check("2 一道解答题：行数在 [min,max]", SPEC.min_lines <= lines <= SPEC.max_lines, str(lines))

# 3. 两道等权分配
two = [mk(1, KIND_SOLVE, 80.0), mk(2, KIND_SOLVE, 80.0)]
pages = run(two)
a, b = [it.answer_lines for it in pages[0].solve_items]
check("3 两道：相等", a == b, f"{a},{b}")

# 4. 三道等权分配
three = [mk(i, KIND_SOLVE, 80.0) for i in range(1, 4)]
pages = run(three)
vals = [it.answer_lines for it in pages[0].solve_items]
check("4 三道：差 ≤1", max(vals) - min(vals) <= 1, str(vals))

# 5. 第四道解答题进下一页
four = [mk(i, KIND_SOLVE, 60.0) for i in range(1, 5)]
pages = run(four)
check(
    "5 第四道解答题换页",
    len(pages) == 2 and len(pages[0].solve_items) <= SPEC.max_solve_per_page,
    f"pages={len(pages)}",
)

# 6. 剩余空间刚好放得下最低 4 行 → 允许放入
need = SPEC.min_lines * LH
first_h = H - need - GAP  # 让第二题刚好卡在边界上
items = [mk(1, KIND_CHOICE, first_h), mk(2, KIND_SOLVE, 0.0)]
pages = run(items)
check("6 刚好够最低行数：不换页", len(pages) == 1, f"pages={len(pages)}")

# 7. 剩余空间不足最低 4 行 → 必须换页
items = [mk(1, KIND_CHOICE, first_h + 1.0), mk(2, KIND_SOLVE, 0.0)]
pages = run(items)
check("7 不足最低行数：换页", len(pages) == 2, f"pages={len(pages)}")

# 8. 某题达到上限后退出分配
lines = allocate_lines(2, 100, 4, 8, 10)
check("8 达到上限退出分配", lines == [10, 10] or (max(lines) == 10 and sum(lines) == 20), str(lines))

# 9. 全部达到上限后留白
lines = allocate_lines(3, 200, 4, 8, 14)
check("9 全部到上限：不再增加", lines == [14, 14, 14], str(lines))

# 10. 最后一页空间不足不溢出（validate_pages 不抛异常即通过）
tight = [mk(1, KIND_SOLVE, 120.0), mk(2, KIND_SOLVE, 120.0), mk(3, KIND_SOLVE, 120.0)]
pages = run(tight)
check("10 紧页不溢出", len(pages) >= 1, f"pages={len(pages)}")

# 11. 余数分配：整数且均衡
lines = allocate_lines(3, 4 * 3 + 5, 4, 8, 14)
check("11 余数均衡", sorted(lines) == [5, 6, 6] or max(lines) - min(lines) <= 1, str(lines))

# 12. 客观题与解答题交错，顺序不变
mixed = [
    mk(1, KIND_CHOICE, 60.0),
    mk(2, KIND_SOLVE, 70.0),
    mk(3, KIND_FILL, 40.0),
    mk(4, KIND_SOLVE, 70.0),
    mk(5, KIND_CHOICE, 60.0),
    mk(6, KIND_SOLVE, 70.0),
    mk(7, KIND_SOLVE, 70.0),
]
pages = run(mixed)
order = [it.index for p in pages for it in p.items]
check("12 顺序保持", order == list(range(1, 8)), str(order))

# 13. 尾页平衡：3+1 的尾页拉平成 2+2
four2 = [mk(i, KIND_SOLVE, 60.0) for i in range(1, 5)]
pages = run(four2)
counts = [len(p.items) for p in pages]
check("13 尾页平衡 3+1→2+2", counts == [2, 2], str(counts))

print()
if FAILS:
    print(f"失败 {len(FAILS)} 项：{FAILS}")
    sys.exit(1)
print("全部通过")
