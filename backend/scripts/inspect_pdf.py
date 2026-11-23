"""分析 PDF：页数、文本型/扫描型、版面、全文导出到 UTF-8 文件。

用法：.venv\\Scripts\\python.exe scripts\\inspect_pdf.py "file.pdf" "out.txt"
"""
import sys

import pymupdf

path = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else "pdf_inspect.txt"

doc = pymupdf.open(path)
lines = [f"pages: {doc.page_count}", f"metadata: {doc.metadata}"]

for i in range(doc.page_count):
    page = doc[i]
    text = page.get_text()
    blocks = page.get_text("blocks")
    xs = sorted({round(b[0]) for b in blocks})
    lines.append(f"\n=== page {i}: chars={len(text)}, blocks={len(blocks)} ===")
    lines.append(f"x0 clusters (block left edges): {xs[:30]}")
    lines.append("--- text ---")
    lines.append(text)

with open(out, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("written", out)
