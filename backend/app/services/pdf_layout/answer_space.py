"""等权重水位法：把可分配的答题行数分给同一页的解答题。"""
from __future__ import annotations


def _raise_evenly(lines: list[int], budget: int, cap: int) -> int:
    """把剩余行数均匀抬到 cap，返回用不完的行数。

    以 1 行为单位轮转，保证整数、确定、余数尽量均衡。
    """
    while budget > 0:
        active = [i for i, v in enumerate(lines) if v < cap]
        if not active:
            return budget
        if budget < len(active):
            for i in active[:budget]:
                lines[i] += 1
            return 0
        for i in active:
            lines[i] += 1
        budget -= len(active)
    return 0


def allocate_lines(
    n: int,
    available_lines: int,
    min_lines: int,
    preferred_lines: int,
    max_lines: int,
) -> list[int]:
    """同页 n 道解答题，等权重分配答题行数。

    1. 都先拿最低行数；
    2. 优先一起抬到理想行数；
    3. 仍有剩余则继续平均抬，达到上限的退出分配；
    4. 全部到上限后剩余空间留白。
    """
    if n <= 0:
        return []
    min_lines = max(1, min_lines)
    preferred_lines = max(min_lines, preferred_lines)
    max_lines = max(preferred_lines, max_lines)

    lines = [min_lines] * n
    budget = available_lines - n * min_lines
    if budget <= 0:
        return lines

    budget = _raise_evenly(lines, budget, preferred_lines)
    if budget > 0:
        _raise_evenly(lines, budget, max_lines)
    return lines
