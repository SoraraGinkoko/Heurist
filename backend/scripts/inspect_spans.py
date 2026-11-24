import pymupdf

doc = pymupdf.open("../试题1【函数与极限】答案.pdf")
page = doc[0]
d = page.get_text("dict")
out = []
for block in d["blocks"]:
    if block.get("type") != 0:
        continue
    for line in block["lines"]:
        for span in line["spans"]:
            t = span["text"]
            if not t.strip():
                continue
            x0, y0, x1, y1 = span["bbox"]
            out.append(
                f"y={y0:6.1f} x={x0:6.1f} size={span['size']:5.1f} flags={span['flags']:3d} text={t!r}"
            )
open("../data/spans_p1.txt", "w", encoding="utf-8").write("\n".join(out))
print("spans:", len(out))
