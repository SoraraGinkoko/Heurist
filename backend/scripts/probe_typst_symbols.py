"""为有问题的符号找可用写法。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import typst  # noqa: E402

HEAD = (
    "#set page(width: 200pt, height: 200pt, margin: 0pt)\n"
    '#set text(font: ("SimSun", "Times New Roman"), size: 11pt)\n'
)


def ok(expr: str) -> bool:
    try:
        typst.compile((HEAD + f"$ {expr} $").encode(), format="pdf", font_paths=["C:/Windows/Fonts"])
        return True
    except Exception:  # noqa: BLE001
        return False


candidates = [
    "infinity", "infty", "∞", "oo",
    "product", "prod", "∏",
    "sect", "inter", "∩", "sect.big", "⋂", "inter.big",
    "union", "∪", "union.big", "⋃",
    "angle.l", "chevron.l", "⟨", "ang", "angle", "inter.big", "⋂", "union.big", "⋃",
    "chevron.r", "⟩",
    "plus.minus", "±", "minus.plus", "∓",
    "approx", "≈", "equiv", "≡", "prop", "∝", "tilde.op", "∼",
    "compose", "∘", "without", "∖", "in.not", "∉", "subset.eq", "⊆",
]
for c in candidates:
    print(("OK   " if ok(c) else "FAIL ") + ascii(c))
