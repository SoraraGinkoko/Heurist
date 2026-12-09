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
    "partial", "nabla", "forall", "exists", "emptyset",
    "sum",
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
    "cap": "inter",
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
    "langle": "chevron.l",
    "rangle": "chevron.r",
    "lvert": "|",
    "rvert": "|",
    "vert": "|",
    "Vert": "||",
    "infty": "infinity",
    "prod": "product",
    "int": "integral",
    "iint": "integral.double",
    "iiint": "integral.triple",
    "oint": "integral.cont",
    "bigcup": "union.big",
    "bigcap": "inter.big",
    "varphi": "phi.alt",
    "varepsilon": "epsilon.alt",
    "vartheta": "theta.alt",
    "varrho": "rho.alt",
    "varsigma": "sigma.alt",
    "varpi": "pi.alt",
}

# 需要丢弃的排版命令（Typst 自动处理）
# 公式里要注入的 Typst 代码，先用占位符写进去，最后统一替换，
# 避免被"字母间插空格"等后处理规则拆坏（0.167em 曾被拆成 0.167e m）。
_FIXED = {
    # 末尾留一个空格：#h(…) 后紧跟 "(" 会被 Typst 当成函数调用
    "\ue200": "#h(0.25em) ",   # \␠
    "\ue201": "#h(0.167em) ",  # \,
    "\ue202": "#h(0.278em) ",  # \;
    "\ue203": "#h(0.222em) ",  # \:
    "\ue204": "#h(-0.167em) ", # \!
    "\ue205": "#h(1em) ",      # \quad
    "\ue206": "#h(2em) ",      # \qquad
}

DROP = (
    "displaystyle", "textstyle", "scriptstyle", "scriptscriptstyle",
    "big", "Big", "bigg", "Bigg", "bigl", "bigr", "Bigl", "Bigr",
    "biggl", "biggr", "Biggl", "Biggr",
    "limits", "nolimits",
)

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
    tex = tex.replace(r"\dfrac", r"\frac")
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
        # aligned / array / matrix 环境
        env_m = re.match(r"\\begin\{(aligned|array|gathered|matrix|pmatrix|bmatrix|vmatrix)\}", tex[i:])
        if env_m:
            env = env_m.group(1)
            start = i + len(env_m.group(0))
            if env == "array" and start < n and tex[start] == "{":
                _, start = _read_group(tex, start)  # 跳过 {ll} 列说明
            end = tex.find("\\end{" + env + "}", start)
            if end < 0:
                raise LatexToTypstError(f"{env} 环境没有 \\end{{{env}}}")
            body = tex[start:end]
            if env == "matrix":
                rows = [r.strip() for r in re.split(r"\\\\", body) if r.strip()]
                cells = [", ".join(_convert(p.strip()) for p in r.split("&")) for r in rows]
                out.append("mat(" + "; ".join(cells) + ")")
            else:
                out.append(_convert_cases(body))
            i = end + len("\\end{" + env + "}")
            continue
        # \frac{a}{b}
        if tex.startswith(r"\frac", i):
            a, j = _read_group(tex, i + 5)
            b, j = _read_group(tex, j)
            out.append(f"frac({_convert(a)}, {_convert(b)})")
            i = j
            continue
        # \underline{A} -> underline(A)
        if tex.startswith(r"\underline", i):
            a, j = _read_group(tex, i + len(r"\underline"))
            out.append(f"underline({_convert(a)})")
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
        m = re.match(r"\\(left|right)\s*(\\[{}|]|[.\\()\[\]|{}])?", tex[i:])
        if m:
            tok = m.group(2) or ""
            if tok.startswith("\\"):
                out.append({"{" : "{", "}": "}", "|": "|"}.get(tok[1], ""))
            elif tok and tok != ".":
                out.append(tok)
            i += len(m.group(0))
            continue
        # \命令
        m = re.match(r"\\([A-Za-z]+)", tex[i:])
        if m:
            name = m.group(1)
            if name in ("quad", "qquad"):
                out.append("\ue205" if name == "quad" else "\ue206")
                i += len(m.group(0))
                continue
            if name in SYMBOL_MAP:
                if out and out[-1] and out[-1][-1].isalnum():
                    out.append(" ")
                out.append(SYMBOL_MAP[name])
                nxt_i = i + len(m.group(0))
                if nxt_i < n and tex[nxt_i] not in " \t\n_^)}],":
                    out.append(" ")
            elif name in SAME_NAME:
                if out and out[-1] and out[-1][-1].isalnum():
                    out.append(" ")
                out.append(name)
                nxt_i = i + len(m.group(0))
                if nxt_i < n and tex[nxt_i] not in " \t\n_^)}],":
                    out.append(" ")
            elif name in DROP:
                pass
            else:
                raise LatexToTypstError(f"不支持的命令 \\{name}")
            i += len(m.group(0))
            continue
        # 转义符号
        if ch == "\\" and i + 1 < n:
            nxt = tex[i + 1]
            # Typst 数学模式里裸写 thin/med 会被当成变量名原样排版，改用占位符注入 #h()
            out.append({" ": "\ue200", ",": "\ue201", ";": "\ue202", ":": "\ue203", "!": "\ue204"}.get(nxt, nxt))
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
    # 需要整体保护的名字：内置函数 + 内部生成的名字 + 纯字母的符号值（integral/times 等）
    # 必须以字母开头：排除 "..." 这种纯标点的符号值，否则会污染文本
    _letter_values = {v for v in SYMBOL_MAP.values() if re.fullmatch(r"[A-Za-z][A-Za-z.]*", v)}
    names = sorted(
        SAME_NAME
        | {"frac", "sqrt", "root", "cases", "quad", "underline", "aligned", "alt"}
        | _letter_values,
        key=len,
        reverse=True,
    )
    for idx, name in enumerate(names):
        ph = chr(0xE000 + idx)
        if re.search(rf"(?<![A-Za-z]){name}(?![A-Za-z])", result):
            result = re.sub(rf"(?<![A-Za-z]){name}(?![A-Za-z])", ph, result)
            protect[ph] = name
    # 带点的符号名（phi.alt / plus.minus 等）同样是整体，不能被拆开
    for idx, val in enumerate(sorted({v for v in SYMBOL_MAP.values() if "." in v})):
        if val in result:
            ph = chr(0xE100 + idx)
            result = result.replace(val, ph)
            protect[ph] = val
    result = re.sub(r"([A-Za-z])(\d)", r"\1 \2", result)
    result = re.sub(r"(?<=[A-Za-z])(?=[A-Za-z])", " ", result)
    # 占位符（受保护的函数名）后面紧跟字母/数字时也要补空格：\sin2x -> sin 2x
    result = re.sub(r"([\ue000-\ue1ff])(?=[0-9A-Za-z])", r"\1 ", result)
    for ph, name in protect.items():
        result = result.replace(ph, name)
    # 连续空格收敛
    result = re.sub(r" {2,}", " ", result).strip()
    return result


def latex_to_typst(tex: str) -> str:
    """把一整段 LaTeX 行内公式转成 Typst 数学。失败时抛 LatexToTypstError。"""
    result = _convert(tex.strip())
    # 占位符只在最外层替换一次：放进 _convert 会被递归调用的后处理拆坏（0.167em -> 0.167e m）
    for ph, code in _FIXED.items():
        result = result.replace(ph, code)
    return result
