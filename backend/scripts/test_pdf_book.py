"""测试答案册 PDF 生成（不走库，只用已有答案）。"""
import sys
from pathlib import Path

sys.path.insert(0, ".")

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import Problem  # noqa: E402
from app.services.pdf_book import build_answer_book  # noqa: E402


async def main() -> None:
    async with SessionLocal() as db:
        rows = list(
            (await db.scalars(select(Problem).where(Problem.id.in_([104, 105, 106, 111])))).all()
        )
    entries = []
    for i, p in enumerate(rows, 1):
        entries.append(
            {
                "index": i,
                "content": p.content,
                "answer": p.answer,
                "analysis": p.analysis,
                "source": "problem" if p.answer else "无答案",
                "source_label": "题库",
            }
        )
    data = build_answer_book("第一章 函数极限连续 测试1", entries)
    out = Path("data") / "pdf_test" / "book.pdf"
    out.write_bytes(data)
    print("saved:", out, "size:", len(data))

    import pymupdf

    doc = pymupdf.open(str(out))
    print("pages:", doc.page_count)
    for i in range(min(2, doc.page_count)):
        pix = doc[i].get_pixmap(dpi=100)
        pix.save(str(Path("data") / "pdf_test" / f"book_p{i + 1}.png"))
    print("previews saved")


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
