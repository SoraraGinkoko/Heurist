"""题面文本处理：LaTeX → Typst 标记、选项拆分、题型判定。"""
from __future__ import annotations

import re

from app.services.latex2typst import LatexToTypstError, latex_to_typst

_FILL_RE = re.compile(r"_{2,}|\\_|\\underline")
_OPTION_MARK = re.compile(r"(?:^|[\s（()）：:，,])[（(]?\s*([A-D])[)）.．、]")
_OPT_SEQ = re.compile(r"(?:(?<=\n)|(?<=\s)|^)[（(]?([A-D])[)）.．、][ \t]*")

# Typst 标记里有特殊含义的字符
_TYPST_ESC = set("#$@*_`[]\\<>")

KIND_CHOICE = "choice"
KIND_FILL = "fill"
KIND_SOLVE = "solve"


def esc(text: str) -> str:
    """普通文本 → Typst 标记。"""
    return "".join("\\" + c if c in _TYPST_ESC else c for c in text)


def math(tex: str) -> str:
    """LaTeX 行内公式 → Typst 行内公式；转换不了退化成文本，不丢内容。"""
    try:
        return "$" + latex_to_typst(tex) + "$"
    except LatexToTypstError:
        return '"' + esc(tex) + '"'


def display(tex: str) -> str:
    """LaTeX 行间公式 → Typst 块级公式（居中、独立成行）。"""
    try:
        return "$ " + latex_to_typst(tex) + " $"
    except LatexToTypstError:
        return '"' + esc(tex) + '"'


def md(text: str) -> str:
    """含 $...$ 的中文题面 → Typst 内容。"""
    flat = re.sub(r"(?:\s*\\?_){3,}\s*", "______", text or "")
    parts = re.split(r"(\$\$[\s\S]*?\$\$|\$[^$\n]+?\$)", flat)
    out: list[str] = []
    for p in parts:
        if p.startswith("$$") and p.endswith("$$") and len(p) > 4:
            # $$...$$ 是行间公式：Typst 里 $ ... $（带空格）才是块级
            out.append(display(p[2:-2]))
        elif p.startswith("$") and p.endswith("$") and len(p) > 2:
            out.append(math(p[1:-1]))
        else:
            out.append(esc(p))
    return "".join(out)


def space_kind(content: str) -> str:
    """题型判定：填空 / 选择 / 解答。

    先判选择题：题干里即使带填空线（"则 … 是____"），只要给了 (A)(B)(C)(D) 就是选择题。
    """
    c = content or ""
    if len(set(_OPTION_MARK.findall(c))) >= 2 and split_choice(c):
        return KIND_CHOICE
    if _FILL_RE.search(c):
        return KIND_FILL
    return KIND_SOLVE


def split_choice(content: str) -> tuple[str, list[tuple[str, str]]] | None:
    """拆出题干和 (A)(B)(C)(D)。"""
    marks = list(_OPT_SEQ.finditer(content or ""))
    if len(marks) < 2:
        return None
    letters = [m.group(1) for m in marks]
    if letters != sorted(letters) or letters[0] != "A":
        return None
    stem = (content or "")[: marks[0].start()].strip()
    opts: list[tuple[str, str]] = []
    for i, m in enumerate(marks):
        start = m.end()
        end = marks[i + 1].start() if i + 1 < len(marks) else len(content)
        opts.append((m.group(1), (content or "")[start:end].strip()))
    return stem, opts


def option_columns(opts: list[tuple[str, str]], line_width: float) -> int:
    """选项自动规划：1×4 / 2×2 / 4×1（按估算宽度选最多能并排的列数）。"""

    def w(t: str) -> float:
        return sum(11.0 if ord(c) > 0x2E80 else 6.0 for c in t)

    widths = [w(t) for _, t in opts]
    gutter = 10.0
    if len(opts) <= 4 and sum(widths) + gutter * 3 <= line_width:
        return 4
    pairs = [widths[i] + widths[i + 1] for i in range(0, len(widths) - 1, 2)]
    if pairs and max(pairs) + gutter <= line_width:
        return 2
    return 1


# ---------- 答案册用：多行/多句文本排版 ----------

_SENT_END = "。；"


def split_sentences(text: str) -> list[str]:
    """按中文句末标点切句，公式（$...$）内部不切。"""
    out: list[str] = []
    buf: list[str] = []
    in_math = False
    for ch in text:
        buf.append(ch)
        if ch == "$":
            in_math = not in_math
        elif not in_math and ch in _SENT_END:
            seg = "".join(buf).strip()
            if seg:
                out.append(seg)
            buf = []
    tail = "".join(buf).strip()
    if tail:
        out.append(tail)
    return out


def _merge_short(rows: list[str], limit: int = 18) -> list[str]:
    """过短的句子并到上一句，避免一行只有几个字。"""
    merged: list[str] = []
    for r in rows:
        if merged and len(r) < limit:
            merged[-1] += r
        else:
            merged.append(r)
    return merged


def md_flow(text: str) -> str:
    """多行/多句文本 → Typst 内容。

    - 空行 → 段落分隔
    - 原有单换行 → 换行（保留模型自己分的结构）
    - 整段一行的 → 按句末标点自动换行，便于阅读
    """
    t = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not t:
        return ""
    paras: list[list[str]] = []
    for para in re.split(r"\n[ \t]*\n", t):
        rows = [r.strip() for r in para.split("\n") if r.strip()]
        if not rows:
            continue
        if len(rows) == 1:
            rows = _merge_short(split_sentences(rows[0]))
        paras.append(rows)
    blocks = [" #linebreak()\n".join(md(r) for r in rows) for rows in paras]
    return "\n\n".join(blocks)