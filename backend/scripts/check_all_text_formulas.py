"""扫描所有题面/答案/解析里的公式，真实编译定位失败项。"""
from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import typst  # noqa: E402

from app.services.latex2typst import LatexToTypstError, latex_to_typst  # noqa: E402
from app.services.pdf_layout.template import PageSpec  # noqa: E402

DB = Path(__file__).resolve().parents[1] / "heurist.db"
MATH_RE = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$", re.S)
HEAD = PageSpec().page_setup()


def scan(label: str, rows: list[tuple[str, str]]) -> list[str]:
    bad: list[str] = []
    total = 0
    for where, text in rows:
        for m in MATH_RE.finditer(text or ""):
            tex = (m.group(1) or m.group(2) or "").strip()
            if not tex:
                continue
            total += 1
            try:
                body = latex_to_typst(tex)
            except LatexToTypstError as e:
                bad.append(f"{label} {where} 转换失败 {e} :: {tex[:50]}")
                continue
            try:
                typst.compile(
                    (HEAD + f"$ {body} $").encode(),
                    format="pdf",
                    font_paths=["C:/Windows/Fonts"],
                )
            except Exception as e:  # noqa: BLE001
                bad.append(f"{label} {where} 渲染失败 {e} :: {tex[:50]} -> {body[:60]}")
    print(f"{label}: {total} 条公式，失败 {len(bad)}")
    return bad


def main() -> None:
    con = sqlite3.connect(DB)
    failures: list[str] = []
    for col in ("content", "answer", "analysis"):
        rows = con.execute(f"select id, {col} from problems where {col} like '%$%'").fetchall()
        failures += scan(f"problems.{col}", [(f"#{i}", t) for i, t in rows])
    for col in ("content", "answer", "analysis"):
        try:
            rows = con.execute(
                f"select id, {col} from answer_book_items where {col} like '%$%'"
            ).fetchall()
        except sqlite3.OperationalError:
            continue
        failures += scan(f"answer_book_items.{col}", [(f"#{i}", t) for i, t in rows])

    if failures:
        print("\n失败明细：")
        for f in failures[:20]:
            print("  -", f)
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
