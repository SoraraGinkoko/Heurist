"""LaTeX 公式 → Typst 数学语法（只为 PDF 渲染服务）。

只覆盖题库里实际出现的写法，遇到不认识的命令会**抛异常**而不是猜，
这样全量回归时能立刻暴露出转换器还缺什么。
"""
import re

# 直接同名映射：Typst 数学里有同名函数/符号
SAME_NAME = {
    "arctan", "arcsin", "arccos", "sin", "cos", "tan", "cot", "sec", "csc",
    "sinh", "cosh", "tanh", "ln", "log", "lg", "exp", "lim", "max", "min",
    "sup", "inf", "det", "gcd", "deg", "dim", "ker", "Pr",
    "alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta",
    "iota", "kappa", "lambda", "mu", "nu", "xi", "pi", "rho", "sigma", "tau",
    "upsilon", "phi", "chi", "psi", "omega",
    "Gamma", "Delta", "Theta", "Lambda", "Xi", "Pi", "Sigma", "Upsilon",
    "Phi", "Psi", "Omega",
    "infty", "partial", "nabla", "forall", "exists", "emptyset",
}

# 符号映射
SYMBOL_MAP = {
    "neq": "!=",
    "ne": "!=",
    "le": "<=",
    "leq": "<=",
    "leqslant": "<=",
    "ge": ">=",
    "geq": ">=",
    "geqslant": ">=",
    "times": "times",
    "cdot": "dot",
    "div": "div",
    "pm": "plus.minus",
    "mp": "minus.plus",
    "in": "in",
    "notin": "in.not",
    "subset": "subset",
    "subseteq": "subset.eq",
    "cup": "union",
    "cap": "sect",
    "to": "->",
    "rightarrow": "->",
    "leftarrow": "<-",
    "Rightarrow": "=>",
    "Leftarrow": "<=",
    "leftrightarrow": "<->",
    "Leftrightarrow": "<=>",
    "approx": "approx",
    "equiv": "equiv",
    "sim": "tilde.op",
    "propto": "prop",
    "ldots": "...",
    "cdots": "...",
    "dots": "...",
    "quad": "quad",
    "qquad": "quad quad",
    "circ": "compose",
    "prime": "'",
    "setminus": "without",
    "varnothing": "emptyset",
    "langle": "angle.l",
    "rangle": "angle.r",
    "lvert": "|",
    "rvert": "|",
    "vert": "|",
    "Vert": "||",
}

# 需要丢弃的排版命令（Typst 自动处理）
DROP = ("displaystyle", "textstyle", "scriptstyle", "scriptscriptstyle")

_UNKNOWN = re.compile(r"\\([A-Za-z]+)")


class LatexToTypstError(Exception):
    """转换器不支持的写法。"""


def _read_group(tex: str, i: int) -> tuple[str, int]:
    """从 i 开始读一个 {...} 组（或单个记号），返回 (内容, 结束位置)。"""
    while i < len(tex) and tex[i] in " \t\n":
        i += 1
    if i >= len(tex):
        raise LatexToTypstError("公式在参数处意外结束")
    if tex[i] != "{":
        # 单记号参数，如 \\frac12
        return tex[i], i + 1
    depth = 0
    start = i + 1
    while i < len(tex):
        if tex[i] == "{":
            depth += 1
        elif tex[i] == "}":
            depth -= 1
            if depth == 0:
                return tex[start:i], i + 1
        i += 1
    raise LatexToTypstError("花括号不匹配")


_PUNCT = re.compile(r"([,.;:，。；：])\s*$")


def _split_punct(s: str) -> tuple[str, str]:
    """把结尾标点拆出来——它必须变成文本，否则会被当成 cases 的参数分隔符。"""
    s = s.strip()
    m = _PUNCT.search(s)
    if m:
        return s[: m.start()].rstrip(), m.group(1)
    return s, ""


def _convert_cases(body: str) -> str:
    """\\begin{cases} 体 → cases(表达式 "," & 条件, ...)"""
    rows = [r.strip() for r in re.split(r"\\\\", body) if r.strip()]
    cells: list[str] = []
    for row in rows:
        row = re.sub(r"\\end\{cases\}.*$", "", row).strip()
        if not row:
            continue
        parts = row.split("&")
        expr, p1 = _split_punct(parts[0])
        cond_raw = " ".join(p.strip() for p in parts[1:]).strip()
        cond, p2 = _split_punct(cond_raw)
        expr_t = _convert(expr)
        cond_t = _convert(cond)
        left = f'{expr_t} "{p1}"' if p1 else expr_t
        if cond_t:
            right = f'{cond_t} "{p2}"' if p2 else cond_t
            cells.append(f"{left} & {right}")
        else:
            cells.append(left)
    return "cases(" + ", ".join(cells) + ")"


def _convert(tex: str) -> str:
    out: list[str] = []
    i = 0
    n = len(tex)
    while i < n:
        ch = tex[i]
        # cases 环境
        if tex.startswith(r"\begin{cases}", i):
            start = i + len(r"\begin{cases}")
            end = tex.find(r"\end{cases}", start)
            if end < 0:
                raise LatexToTypstError("cases 环境没有 \\end{cases}")
            out.append(_convert_cases(tex[start:end]))
            i = end + len(r"\end{cases}")
            continue
        # \frac{a}{b}
        if tex.startswith(r"\frac", i):
            a, j = _read_group(tex, i + 5)
            b, j = _read_group(tex, j)
            out.append(f"frac({_convert(a)}, {_convert(b)})")
            i = j
            continue
        # \sqrt[n]{a} / \sqrt{a}
        if tex.startswith(r"\sqrt", i):
            j = i + 5
            root = None
            while j < n and tex[j] in " \t\n":
                j += 1
            if j < n and tex[j] == "[":
                close = tex.find("]", j)
                if close < 0:
                    raise LatexToTypstError("\\sqrt 的 [n] 没闭合")
                root = tex[j + 1 : close]
                j = close + 1
            a, j = _read_group(tex, j)
            out.append(f"root({_convert(root)}, {_convert(a)})" if root else f"sqrt({_convert(a)})")
            i = j
            continue
        # \mathrm{x} / \text{x} / \mathbf{x}
        m = re.match(r"\\(mathrm|text|mathbf|mathit|operatorname)\s*\{", tex[i:])
        if m:
            a, j = _read_group(tex, i + len(m.group(0)) - 1)
            inner = _convert(a)
            if m.group(1) in ("mathbf",):
                out.append(f"bold({inner})")
            else:
                out.append(f'"{inner}"' if inner.isascii() and inner.isalpha() else inner)
            i = j
            continue
        # 丢弃命令
        m = re.match(r"\\(displaystyle|textstyle|scriptstyle|scriptscriptstyle)\b", tex[i:])
        if m:
            i += len(m.group(0))
            continue
        # \left / \right
        m = re.match(r"\\(left|right)([.\\{}()\[\]|])?", tex[i:])
        if m:
            if m.group(2):
                out.append(m.group(2) if m.group(2) not in "\\" else "|")
            i += len(m.group(0))
            continue
        # \命令
        m = re.match(r"\\([A-Za-z]+)", tex[i:])
        if m:
            name = m.group(1)
            if name in SYMBOL_MAP:
                out.append(SYMBOL_MAP[name])
            elif name in SAME_NAME:
                out.append(name)
            elif name in DROP:
                pass
            else:
                raise LatexToTypstError(f"不支持的命令 \\{name}")
            i += len(m.group(0))
            continue
        # 转义符号
        if ch == "\\" and i + 1 < n:
            nxt = tex[i + 1]
            out.append({" " : " ", ",": "thin", ";": "med", ":": "med", "!": ""}.get(nxt, nxt))
            i += 2
            continue
        # 上下标：Typst 里 ^{..} 的花括号是字面量，必须换成 ^(..)
        if ch in "^_" and i + 1 < n:
            j = i + 1
            while j < n and tex[j] in " \t\n":
                j += 1
            if j < n and tex[j] == "{":
                inner, k = _read_group(tex, j)
                out.append(f"{ch}({_convert(inner)})")
                i = k
                continue
            if j < n and tex[j] == "\\":
                m2 = re.match(r"\\([A-Za-z]+)", tex[j:])
                if m2:
                    nm = m2.group(1)
                    rep = SYMBOL_MAP.get(nm, nm if nm in SAME_NAME else None)
                    if rep is not None:
                        out.append(f"{ch} {rep}")
                        i = j + len(m2.group(0))
                        continue
        out.append(ch)
        i += 1
    result = "".join(out)
    # LaTeX 里 x2 / ax / xsin 都是隐式乘法，Typst 会把连续字母当成变量名或函数名。
    # 先把已知函数名替换成占位符，插入空格后再还原。
    protect: dict[str, str] = {}
    for idx, name in enumerate(sorted(SAME_NAME | {"frac", "sqrt", "root", "cases", "quad"}, key=len, reverse=True)):
        ph = f"\x01{idx}\x01"
        if re.search(rf"\b{name}\b", result):
            result = re.sub(rf"\b{name}\b", ph, result)
            protect[ph] = name
    result = re.sub(r"([A-Za-z])(\d)", r"\1 \2", result)
    result = re.sub(r"(?<=[A-Za-z])(?=[A-Za-z])", " ", result)
    for ph, name in protect.items():
        result = result.replace(ph, name)
    # 连续空格收敛
    result = re.sub(r" {2,}", " ", result).strip()
    return result


def latex_to_typst(tex: str) -> str:
    """把一整段 LaTeX 行内公式转成 Typst 数学。失败时抛 LatexToTypstError。"""
    result = _convert(tex.strip())
    return result
