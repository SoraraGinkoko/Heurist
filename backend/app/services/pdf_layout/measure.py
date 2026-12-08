"""用 Typst 排版引擎测量内容真实高度（不做字符数估算）。

注意：measure() 里的 `width: 100%` 取的是「当前行剩余宽度」，
前面若排着别的文字，宽度会被压窄导致折行、高度虚高。
所以测量块一律用**绝对宽度**。
"""
from __future__ import annotations

import logging
import re
from functools import lru_cache

import pymupdf
import typst

from app.services.pdf_layout.template import PageSpec

logger = logging.getLogger("pdf_layout.measure")

FONT_DIRS = ["C:/Windows/Fonts"]

# 测量用一个足够高的页面，避免内容被分页打断
_MEASURE_PAGE_HEIGHT = 6000.0


def _doc_head(width: float) -> str:
    spec = PageSpec()
    return (
        f'#set page(width: {width}pt, height: {_MEASURE_PAGE_HEIGHT}pt, margin: 0pt)\n'
        f'#set text(font: ("{spec.body_fonts[0]}", "{spec.body_fonts[1]}"), '
        f'size: {spec.font_size}pt, lang: "zh")\n'
        f"#set par(justify: false, leading: {spec.leading}em)\n"
        "#set block(spacing: 0pt, above: 0pt, below: 0pt)\n"
    )


@lru_cache(maxsize=1)
def measured_line_height() -> float:
    """实测答题行高（pt），用于校验模板行高。"""
    spec = PageSpec()
    w = spec.content_width
    body = "\n".join(
        [
            f"#context [L1=#repr(measure(block(width: {w}pt)[测]).height)]",
            f"#context [L2=#repr(measure(block(width: {w}pt)[测 #linebreak() 测]).height)]",
        ]
    )
    try:
        data = typst.compile((_doc_head(w) + body).encode(), format="pdf", font_paths=FONT_DIRS)
        text = pymupdf.open(stream=data, filetype="pdf")[0].get_text()
        vals = {m.group(1): float(m.group(2)) for m in re.finditer(r"([A-Z0-9]+)=([\d.]+)pt", text)}
        lh = vals.get("L2", 0.0) - vals.get("L1", 0.0)
        if lh > 0:
            return lh
    except Exception:  # noqa: BLE001
        logger.warning("行高测量失败，回退模板行高", exc_info=True)
    return spec.line_height


def answer_line_height() -> float:
    """答题区使用的行高：按模板固定行高（字号不变、行距不变）。"""
    return PageSpec().line_height


def measure_heights(bodies: list[str]) -> list[float]:
    """批量测量每个 block 的真实渲染高度（pt）。

    用 Typst 的 measure() 在排版引擎内部量，结果可加（已验证误差 0）。
    """
    if not bodies:
        return []
    spec = PageSpec()
    w = spec.content_width
    lines = [
        f"#context [H{i}=#repr(measure(block(width: {w}pt)[{body}]).height)]"
        for i, body in enumerate(bodies)
    ]
    try:
        data = typst.compile(
            (_doc_head(w) + "\n".join(lines)).encode(), format="pdf", font_paths=FONT_DIRS
        )
        text = pymupdf.open(stream=data, filetype="pdf")[0].get_text()
        vals = {m.group(1): float(m.group(2)) for m in re.finditer(r"H(\d+)=([\d.]+)pt", text)}
    except Exception:  # noqa: BLE001
        logger.warning("批量高度测量失败", exc_info=True)
        vals = {}

    out: list[float] = []
    for i in range(len(bodies)):
        h = vals.get(str(i))
        if h is None:
            logger.warning("第 %d 题高度测量失败，按模板行高估", i)
            h = 3 * spec.line_height
        out.append(max(h, spec.line_height))
    return out
