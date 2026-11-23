"""对比两种 PDF 文本提取方案，输出到 UTF-8 文件。

1. pymupdf4llm：PyMuPDF 官方 Markdown 提取（内置版面分析）
2. 位置重建：spans 按 y 分行、按 x 排序后拼接
"""
import sys

import pymupdf

path = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else "extract_compare.txt"

doc = pymupdf.open(path)

# --- 方案 1：pymupdf4llm ---
lines = ["=" * 60, "方案1: pymupdf4llm.to_markdown (page 0)", "=" * 60]
try:
    import pymupdf4llm
    md = pymupdf4llm.to_markdown(doc, pages=[0])
    lines.append(md)
except Exception as e:
    lines.append(f"pymupdf4llm 失败: {e}")

# --- 方案 2：按坐标重建 ---
lines.append("\n" + "=" * 60)
lines.append("方案2: 位置重建 (page 0, 前 40 行)")
lines.append("=" * 60)

page = doc[0]
d = page.get_text("dict")
spans = []
for block in d["blocks"]:
    if block.get("type") != 0:
        continue
    for line in block["lines"]:
        for span in line["spans"]:
            text = span["text"]
            if not text.strip():
                continue
            x0, y0, x1, y1 = span["bbox"]
            spans.append((y0, x0, text))

# 按 y 分行（同一行容差 3pt），再按 x 排序
spans.sort(key=lambda s: (s[0], s[1]))
rows = []
cur_y = None
cur = []
for y0, x0, text in spans:
    if cur_y is None or abs(y0 - cur_y) > 3:
        if cur:
            rows.append((cur_y, sorted(cur, key=lambda t: t[1])))
        cur = []
        cur_y = y0
    cur.append((text, x0))
if cur:
    rows.append((cur_y, sorted(cur, key=lambda t: t[1])))

for i, (y, items) in enumerate(rows[:40]):
    line_text = "".join(t for t, x in items)
    lines.append(f"[y={y:.0f}] {line_text}")

with open(out, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("written", out)
