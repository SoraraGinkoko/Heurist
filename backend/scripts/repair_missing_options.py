"""补回被提取阶段丢掉的选项。

场景：题干里有填空线、且 content 里没有 (A)(B)(C)(D)，但同一来源的
MinerU 原始块里其实有完整选项 → 把选项块接回题干后面，题面里的
填空线还原成（ ）。

用法：
    python backend/scripts/repair_missing_options.py            # 只报告
    python backend/scripts/repair_missing_options.py --apply     # 实际写库
"""
from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
DB = BACKEND / "heurist.db"

BLANK_RE = re.compile(r"(?:\\?_|\s){3,}")
OPT_BLOCK_RE = re.compile(r"\(A\)[\s\S]*?(?=\n\s*\n|\Z)")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
MATH_RE = re.compile(r"\$[^$]*\$")


def stem_key(content: str) -> str:
    """题干的指纹：去掉公式和标点后取一段中文，用于在原始块里定位。"""
    text = MATH_RE.sub("", content or "")
    cjk = "".join(CJK_RE.findall(text))
    # 取尾部的连续中文（题干末尾通常是引用里的原文，能在原始块里直接命中）
    return cjk


def find_options(chunks: list[str], key: str) -> str | None:
    """高置信匹配：选项块必须紧跟在题干之后，且 A/B/C/D 都在。"""
    if not key:
        return None
    for chunk in chunks:
        pos = -1
        for n in (12, 10, 8, 6, 5):  # 由长到短尝试，公式夹在中间时用短后缀
            if len(key) < n:
                continue
            pos = chunk.find(key[-n:])
            if pos >= 0:
                break
        if pos < 0:
            continue
        window = chunk[pos: pos + 600]
        m = OPT_BLOCK_RE.search(window)
        if not m:
            continue
        block = m.group(0)
        if not all(f"({x})" in block for x in "ABCD"):
            continue
        if m.start() > 400:  # 离题干太远，可能是别的题的选项
            continue
        return re.sub(r"\s*\n\s*", " ", block).strip()
    return None


def main() -> None:
    apply = "--apply" in sys.argv
    con = sqlite3.connect(DB)
    problems = con.execute("select id, content, source_name from problems").fetchall()
    docs = con.execute("select id, source_name from documents").fetchall()
    doc_by_source = {name: did for did, name in docs}

    fixed: list[tuple[int, str]] = []
    for pid, content, source_name in problems:
        content = content or ""
        if "(A)" in content or not BLANK_RE.search(content):
            continue
        did = doc_by_source.get(source_name)
        if did is None:
            continue
        chunks = [r[0] for r in con.execute(
            "select content from document_chunks where document_id = ?", (did,)
        )]
        opts = find_options(chunks, stem_key(content))
        if not opts:
            continue
        stem = BLANK_RE.sub("（ ）", content).rstrip()
        fixed.append((pid, stem + "\n" + opts))

    print(f"可补回选项的题目：{len(fixed)} 条")
    for pid, new in fixed:
        print(f"  #{pid} -> {new[:90]}...")

    if apply and fixed:
        for pid, new in fixed:
            con.execute("update problems set content = ? where id = ?", (new, pid))
        con.commit()
        print(f"已写入 {len(fixed)} 条")


if __name__ == "__main__":
    main()
