"""生成排版测试样例 PDF（含 1/2/3 道解答题的混合页面）。"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pymupdf  # noqa: E402

from app.services.pdf_book import build_blank_paper  # noqa: E402

OUT = Path(r"C:\Users\32089\Desktop\Work\Heurist\backend\data\papers")
DB = Path(r"C:\Users\32089\Desktop\Work\Heurist\backend\heurist.db")


def load_paper3() -> list[dict]:
    con = sqlite3.connect(DB)
    rows = con.execute(
        "select p.content from paper_items pi join problems p on p.id = pi.problem_id "
        "where pi.paper_id = 3 order by pi.seq"
    ).fetchall()
    return [{"index": i, "content": r[0]} for i, r in enumerate(rows, 1)]


def solve_only(items: list[dict]) -> list[dict]:
    from app.services.pdf_layout.text import KIND_SOLVE, space_kind

    return [it for it in items if space_kind(it["content"]) == KIND_SOLVE]


def obj_only(items: list[dict]) -> list[dict]:
    from app.services.pdf_layout.text import KIND_SOLVE, space_kind

    return [it for it in items if space_kind(it["content"]) != KIND_SOLVE]


def dump(name: str, items: list[dict]) -> None:
    data = build_blank_paper("test", items)
    path = OUT / f"{name}.pdf"
    path.write_bytes(data)
    doc = pymupdf.open(str(path))
    per_page = [len(p.get_text("dict")["blocks"]) for p in doc]
    print(f"{name}: {len(items)} 题 → {doc.page_count} 页 (blocks/page={per_page})")


def main() -> None:
    all_items = load_paper3()
    solves = solve_only(all_items)
    objs = obj_only(all_items)

    # 场景 A：1 道解答题
    dump("sample_1solve", solves[:1])
    # 场景 B：2 道解答题
    dump("sample_2solve", solves[:2])
    # 场景 C：3 道解答题
    dump("sample_3solve", solves[:3])
    # 场景 D：4 道解答题 → 必须分 2 页
    dump("sample_4solve", solves[:4])
    # 场景 E：客观题 + 3 道解答题混合
    dump("sample_mixed", objs[:3] + solves[:3])
    # 真实整卷
    dump("paper3_layout", all_items)


if __name__ == "__main__":
    main()
