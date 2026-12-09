"""按真实使用场景校验符号：LaTeX 命令放进各种上下文，走完整转换链路再编译。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import typst  # noqa: E402

from app.services.latex2typst import SAME_NAME, SYMBOL_MAP, latex_to_typst  # noqa: E402
from app.services.pdf_layout.template import PageSpec  # noqa: E402

HEAD = PageSpec().page_setup()

# 真实题面里出现过的组合方式
CONTEXTS = [
    ("bare", r"{cmd}"),
    ("paren", r"{cmd}(x)"),
    ("space", r"{cmd} x"),
    ("adjacent", r"{cmd}\alpha"),
    ("power", r"{cmd}^2"),
    ("frac", r"\frac{1}{{cmd}}"),
    ("cases", r"\begin{cases} {cmd}, & x > 0 \\ 0, & x \leq 0 \end{cases}"),
]


def compile_ok(body: str) -> bool:
    try:
        typst.compile((HEAD + f"$ {body} $").encode(), format="pdf", font_paths=["C:/Windows/Fonts"])
        return True
    except Exception:  # noqa: BLE001
        return False


def main() -> None:
    bad: list[str] = []
    for latex in sorted(set(SAME_NAME) | set(SYMBOL_MAP)):
        for label, tpl in CONTEXTS:
            tex = tpl.replace("{cmd}", latex)
            try:
                body = latex_to_typst(tex)
            except Exception as e:  # noqa: BLE001
                bad.append(f"\\{latex} [{label}] 转换失败 {e}")
                continue
            if not compile_ok(body):
                bad.append(f"\\{latex} [{label}] -> $ {body} $")

    print(f"检查 {len(set(SAME_NAME) | set(SYMBOL_MAP))} 个命令 × {len(CONTEXTS)} 种上下文")
    print(f"失败 {len(bad)} 项")
    for b in bad[:40]:
        print("  -", b)
    if bad:
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
