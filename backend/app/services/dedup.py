"""题目去重：纯算法（归一化 + SimHash + 并查集分组），不调用 AI。

思路：
1. 归一化：去掉排版噪声（LaTeX 格式化命令、空白、标点、全角），保留数学语义；
2. 精确重复：归一化后完全相同 → 直接归组；
3. 近似重复：SimHash（字符 3-gram）+ 海明距离 → 归组；
4. 并查集把传递关系合并成组。
"""
from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from typing import Iterable

# 只去除「排版噪声」，保留 \sin、\lim 等语义命令
_LATEX_FORMAT = re.compile(
    r"\\(?:left|right|bigl|bigr|Bigl|Bigr|biggl|biggr|Biggl|Biggr"
    r"|displaystyle|textstyle|scriptstyle|quad|qquad|,|;|:|!| )"
)
_WHITESPACE = re.compile(r"\s+")
# 中英文标点与括号（括号本身不携带数学含义，统一去掉）
_PUNCT = re.compile(r"[，。、；：！？（）()\[\]【】{}“”‘’\"'·,.;:!?\-—_|/\\]")
_FULLWIDTH = str.maketrans("０１２３４５６７８９＿　", "0123456789_ ")
# 等价写法归一化：让同一道题的不同 LaTeX 写法落到同一结果
_CANON = [
    ("\\leq", ""), ("\\le", ""), ("\\geq", ""), ("\\ge", ""), ("\\neq", ""), ("\\ne", ""),
    ("\\rightarrow", ""), ("\\to", ""), ("\\cdot", ""), ("\\times", ""), ("\\infty", ""),
    ("\\prime", ""), ("\\mathrm", ""), ("\\mathbf", ""), ("\\mathit", ""), ("\\text", ""),
    ("\\operatorname", ""), ("\\dfrac", "\\frac"), ("\\tfrac", "\\frac"),
]


def normalize(content: str) -> str:
    s = content or ""
    s = _LATEX_FORMAT.sub("", s)
    for a, b in _CANON:
        s = s.replace(a, b)
    s = s.translate(_FULLWIDTH)
    # 数学运算符与题首动词：不同来源写法不同，但不影响「是否同一题」
    s = s.replace("=", "").replace("^", "").replace("_", "")
    s = re.sub(r"^(求|计算|证明|求解|试求|试证|求极限|计算极限)", "", s)
    s = _WHITESPACE.sub("", s)
    s = _PUNCT.sub("", s)
    return s.lower()


def _shingles(s: str, k: int = 3) -> Iterable[str]:
    if len(s) <= k:
        yield s
        return
    for i in range(len(s) - k + 1):
        yield s[i : i + k]


def simhash(s: str, bits: int = 64) -> int:
    weights = [0] * bits
    for sh in _shingles(s):
        h = int.from_bytes(hashlib.md5(sh.encode("utf-8")).digest()[:8], "big")
        for i in range(bits):
            weights[i] += 1 if (h >> i) & 1 else -1
    out = 0
    for i in range(bits):
        if weights[i] >= 0:
            out |= 1 << i
    return out


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


class _DSU:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def find_duplicate_groups(items: list[dict], max_hamming: int = 3) -> list[list[int]]:
    """items: [{id, content, ...}]；返回重复组（每组为 items 下标列表）。"""
    n = len(items)
    if n < 2:
        return []

    normalized = [normalize(it.get("content", "")) for it in items]
    hashes = [hashlib.sha1(s.encode("utf-8")).hexdigest() for s in normalized]
    sims = [simhash(s) for s in normalized]

    dsu = _DSU(n)

    # 1) 精确重复
    by_hash: dict[str, int] = {}
    for i, h in enumerate(hashes):
        if h in by_hash:
            dsu.union(by_hash[h], i)
        else:
            by_hash[h] = i

    # 2) 近似重复（跳过已精确相同的对）
    for i in range(n):
        for j in range(i + 1, n):
            if hashes[i] == hashes[j]:
                continue
            if hamming(sims[i], sims[j]) <= max_hamming:
                dsu.union(i, j)

    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(n):
        groups[dsu.find(i)].append(i)
    return [g for g in groups.values() if len(g) > 1]


def group_similarity(indices: list[int], items: list[dict]) -> float:
    """组内平均相似度（1 - 归一化海明距离），仅用于展示。"""
    if len(indices) < 2:
        return 1.0
    sims = [simhash(normalize(items[i].get("content", ""))) for i in indices]
    pairs = 0
    total = 0.0
    for a in range(len(sims)):
        for b in range(a + 1, len(sims)):
            total += 1 - hamming(sims[a], sims[b]) / 64
            pairs += 1
    return round(total / pairs, 3) if pairs else 0.0
