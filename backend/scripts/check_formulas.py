"""用真实编译校验题库里的全部公式（LaTeX → Typst → 渲染）。"""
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


def main() -> None:
    con = sqlite3.connect(DB)
    rows = con.execute("select id, content from problems where content like '%$%'").fetchall()

    total = ok = conv_fail = render_fail = 0
    fails: list[str] = []
    for pid, content in rows:
        for m in MATH_RE.finditer(content or ""):
            tex = (m.group(1) or m.group(2) or "").strip()
            if not tex:
                continue
            total += 1
            try:
                body = latex_to_typst(tex)
            except LatexToTypstError as e:
                conv_fail += 1
                fails.append(f"#{pid} 转换失败 {e} :: {tex[:60]}")
                continue
            try:
                typst.compile(
                    (HEAD + f"$ {body} $").encode(),
                    format="pdf",
                    font_paths=["C:/Windows/Fonts"],
                )
                ok += 1
            except Exception as e:  # noqa: BLE001
                render_fail += 1
                fails.append(f"#{pid} 渲染失败 {type(e).__name__}: {e} :: {tex[:60]}")

    print(f"公式 {total} 个 | 通过 {ok} | 转换失败 {conv_fail} | 渲染失败 {render_fail}")
    for f in fails[:20]:
        print("  -", f)
    if fails:
        sys.exit(1)


if __name__ == "__main__":
    main()
