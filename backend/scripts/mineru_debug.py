import traceback

from mineru.parser import parse

try:
    r = parse(
        "../试题1【函数与极限】答案.pdf",
        tier="standard",
        ocr_mode="auto",
        image_analysis=True,
        page_range="",
    )
    print("OK:", type(r))
except Exception:
    traceback.print_exc()
