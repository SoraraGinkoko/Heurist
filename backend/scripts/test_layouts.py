"""生成「答案速查」布局预览 + 详细解析（含题干）示例。"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, ".")

import pymupdf  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import selectinload  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import AnswerBook, Problem  # noqa: E402
from app.services.pdf_book import build_answer_book  # noqa: E402

OUT = Path("data") / "pdf_test"


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    async with SessionLocal() as db:
        book = await db.scalar(
            select(AnswerBook)
            .options(selectinload(AnswerBook.items))
            .where(AnswerBook.id == 1)
        )
        if book is None:
            print("no book")
            return
        entries = [
            {"index": it.seq, "content": None, "answer": it.answer, "analysis": None}
            for it in book.items
        ]
        pids = [it.problem_id for it in book.items[:4] if it.problem_id]
        problems = {
            p.id: p
            for p in (await db.scalars(select(Problem).where(Problem.id.in_(pids)))).all()
        }
        detail_entries = []
        for i, it in enumerate(book.items[:4], 1):
            p = problems.get(it.problem_id) if it.problem_id else None
            detail_entries.append(
                {
                    "index": i,
                    "content": p.content if p else None,
                    "answer": it.answer,
                    "analysis": it.analysis,
                }
            )

    # 1) 速查（自适应）
    data = build_answer_book("第一章 函数极限连续 测试1", entries, layout="adaptive", details=False)
    (OUT / "layout_adaptive_v2.pdf").write_bytes(data)
    doc = pymupdf.open(stream=data, filetype="pdf")
    doc[0].get_pixmap(dpi=100).save(str(OUT / "layout_adaptive_v2.png"))
    print("quick pages:", doc.page_count)

    # 2) 详细解析（含题干）
    data2 = build_answer_book("详细解析示例", detail_entries, layout="adaptive")
    (OUT / "detail_sample.pdf").write_bytes(data2)
    doc2 = pymupdf.open(stream=data2, filetype="pdf")
    doc2[min(1, doc2.page_count - 1)].get_pixmap(dpi=100).save(str(OUT / "detail_sample.png"))
    print("detail pages:", doc2.page_count)


if __name__ == "__main__":
    asyncio.run(main())
