import sys
from pathlib import Path

sys.path.insert(0, ".")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pymupdf

OUT = Path("data") / "pdf_test"
OUT.mkdir(parents=True, exist_ok=True)

# 1) 公式 -> PNG
fig = plt.figure(figsize=(0.6, 0.35))
fig.text(0, 0, r"$\frac{1}{12}$", fontsize=24)
fig.savefig(OUT / "f1.png", transparent=True, bbox_inches="tight", pad_inches=0.02)
plt.close(fig)

# 2) HTML -> PDF
import base64

b64 = base64.b64encode((OUT / "f1.png").read_bytes()).decode()
img = f"data:image/png;base64,{b64}"
html = (
    "<p>1. 设常数 a，则极限等于 " f'<img src="{img}" style="height:14px;vertical-align:middle;"/>'
    " 。</p>"
    "<p>解析：利用等价无穷小替换，得到结果。</p>"
)
css = """
body { font-family: sans-serif; font-size: 11pt; }
p { margin: 4px 0; }
"""

doc = pymupdf.open()
page = doc.new_page()
page.insert_htmlbox(pymupdf.Rect(50, 50, 545, 790), html, css=css)
out = OUT / "test.pdf"
doc.save(out)
print("saved:", out, "size:", out.stat().st_size)
