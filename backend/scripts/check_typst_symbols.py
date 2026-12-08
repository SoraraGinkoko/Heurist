"""校验 LaTeX→Typst 符号表：凡是我们映射出去的 Typst 名字，逐个试渲染。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import typst  # noqa: E402

from app.services.latex2typst import SAME_NAME, SYMBOL_MAP  # noqa: E402

HEAD = (
    "#set page(width: 200pt, height: 200pt, margin: 0pt)\n"
    '#set text(font: ("SimSun", "Times New Roman"), size: 11pt)\n'
)


def renders(expr: str) -> bool:
    try:
        typst.compile((HEAD + f"$ {expr} $").encode(), format="pdf", font_paths=["C:/Windows/Fonts"])
        return True
    except Exception:  # noqa: BLE001
        return False


bad: list[tuple[str, str]] = []
for name in sorted(SAME_NAME):
    if not renders(name):
        bad.append((name, name))
for latex, target in sorted(SYMBOL_MAP.items()):
    if not renders(target):
        bad.append((latex, target))

print(f"检查 {len(SAME_NAME)} 个同名符号 + {len(SYMBOL_MAP)} 个映射")
if bad:
    print(f"不可用 {len(bad)} 个：")
    for latex, target in bad:
        print(f"  \\{latex} -> {target}")
    sys.exit(1)
print("全部可用")
