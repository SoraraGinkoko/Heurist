import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / "test" / "★第一章【函数极限连续】试题1 （选填）.pdf"

doc = pymupdf.open(str(PDF))
parts = []
for i, page in enumerate(doc):
    parts.append(f"\n\n===== PAGE {i + 1} =====\n" + page.get_text())
md = "".join(parts)
out = ROOT / "test" / "extracted.txt"
out.write_text(md, encoding="utf-8")
print("chars:", len(md))
print("written:", out)
