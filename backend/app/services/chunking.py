"""文档分块与规则式多标签分类。

- 分节依据：标题（#/##）+ 隐式题号（**1 .** / **43.** / 1.）
- section 过长再按空行拆段落（父子块）
- 每个块给 primary_type + tags（多标签）
"""
import re

_HEADING = re.compile(r"^(#{1,4})\s*(.+?)\s*$")
# 隐式分节：**1 .** / **43.** / **4 4 .**
_IMPLICIT = re.compile(r"^(?:\*\*\s*)?(\d{1,3}(?:\s+\d{1,3})*)\s*[.．、](?!\d)")

# 顺序即优先级：命中越靠前越可能是主类型（MULTILINE 让 ^ 匹配每一行）
_TYPE_RULES: list[tuple[str, re.Pattern[str]]] = [
    # 题目：**1.** 加粗题号，或「数字. + 题目特征词」，避免把「1. 等价无穷小替换」误判成题目
    (
        "problem",
        re.compile(
            r"^\s*第\s*\d+\s*题"
            r"|^\s*\*\*\s*\d+"
            r"|^\s*\d+[.．、]\s*(?:设|求|证明|已知|计算|若|当|对|下列|判断|选择|填空|讨论|函数|方程|极限|不等式|\$)"
            r"|例题|例\s*\d|【题】",
            re.M,
        ),
    ),
    ("solution", re.compile(r"^\s*\*\*?\s*解|^\s*解\s*[析答]?\s*[:：]|^\s*证\s*[:：]|^\s*证明\s*[:：]|^\s*\*\*?\s*证", re.M)),
    ("definition", re.compile(r"定义|概念", re.M)),
    ("theorem", re.compile(r"定理|性质|推论|引理", re.M)),
    ("formula", re.compile(r"公式|常用公式|公式表|等价无穷小", re.M)),
    ("lecture_method", re.compile(r"方法|技巧|总结|套路|注\s*[:：]|评注|注意", re.M)),
    ("common_form", re.compile(r"常见形式|变形|标准形式", re.M)),
]


def classify(text: str) -> tuple[str, list[str]]:
    """返回 (primary_type, tags)。多标签：可能同时是 lecture_method + formula。"""
    t = text or ""
    tags = [label for label, pat in _TYPE_RULES if pat.search(t)]
    return (tags[0] if tags else "other"), tags


def _split_sections(md: str) -> list[dict]:
    sections: list[dict] = []
    cur_heading: str | None = None
    cur: list[str] = []

    def flush() -> None:
        nonlocal cur_heading, cur
        body = "\n".join(cur).strip()
        if body or cur_heading:
            sections.append({"heading": cur_heading, "content": body})
        cur_heading, cur = None, []

    for raw in md.splitlines():
        line = raw.rstrip()
        m = _HEADING.match(line)
        if m:
            flush()
            cur_heading = m.group(2)
            continue
        im = _IMPLICIT.match(line.strip())
        if im:
            flush()
            cur_heading = f"第 {im.group(1).replace(' ', '')} 题"
            cur.append(line)
            continue
        cur.append(line)
    flush()
    return sections


def build_chunks(md: str, *, max_section_chars: int = 1200) -> list[dict]:
    """把 markdown 建成块列表。

    每项字段：heading / content / primary_type / tags / parent_index / order_index。
    parent_index 指向本列表中「所属 section 块」的下标；section 块自身为 None。
    """
    chunks: list[dict] = []
    for sec in _split_sections(md):
        heading = sec["heading"]
        body = sec["content"]
        if not body and not heading:
            continue

        sec_type, sec_tags = classify(f"{heading or ''}\n{body[:200]}")
        parent_idx = len(chunks)
        chunks.append(
            {
                "heading": heading,
                "content": body if len(body) <= max_section_chars else body[:max_section_chars],
                "primary_type": sec_type,
                "tags": sec_tags,
                "parent_index": None,
            }
        )

        if len(body) > max_section_chars:
            paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
            for para in paras:
                p_type, p_tags = classify(para[:120])
                chunks.append(
                    {
                        "heading": heading,
                        "content": para,
                        "primary_type": p_type,
                        "tags": p_tags,
                        "parent_index": parent_idx,
                    }
                )

    for i, c in enumerate(chunks):
        c["order_index"] = i
    return chunks
