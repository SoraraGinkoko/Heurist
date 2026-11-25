"""PDF 文本提取。

优先用 pymupdf4llm（内置版面分析，能按视觉顺序重建被拆散的公式片段）；
若不可用则退回原生 get_text。同时标记扫描页（无文字层）。
"""
from dataclasses import dataclass

import pymupdf


@dataclass
class ExtractedPage:
    page: int          # 1-based 页码
    chars: int         # 原生文本字符数（用于判断扫描页）
    is_scan: bool      # 是否像扫描页（文字层几乎为空）
    text: str          # 提取文本（pymupdf4llm 版面重建结果）


def extract_pdf(path: str) -> list[ExtractedPage]:
    doc = pymupdf.open(path)
    raw_texts = {i: doc[i].get_text() for i in range(doc.page_count)}

    chunks: list[dict]
    try:
        import pymupdf4llm

        chunks = pymupdf4llm.to_markdown(doc, page_chunks=True)
    except Exception:
        chunks = [{"metadata": {"page": i}, "text": raw_texts[i]} for i in range(doc.page_count)]

    pages: list[ExtractedPage] = []
    for idx, ch in enumerate(chunks):
        meta = ch.get("metadata", {}) or {}
        pno = meta.get("page_number")
        page_no = int(pno) if pno is not None else idx + 1  # page_number 为 1-based
        raw = raw_texts.get(page_no - 1, "")
        text = ch.get("text") or ""
        if len(text.strip()) < 20 and len(raw.strip()) >= 20:
            text = raw
        pages.append(
            ExtractedPage(
                page=page_no,
                chars=len(raw.strip()),
                is_scan=len(raw.strip()) < 20,
                text=text,
            )
        )
    return pages
