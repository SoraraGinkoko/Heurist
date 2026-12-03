from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db import get_db
from app.models import AnswerBook, AnswerBookItem, Paper, Problem, WrongProblem

router = APIRouter()


@router.get("/answer-books")
async def list_books(db: AsyncSession = Depends(get_db)):
    books = list(
        (
            await db.scalars(
                select(AnswerBook).options(selectinload(AnswerBook.items)).order_by(AnswerBook.id.desc())
            )
        ).all()
    )
    return [
        {
            "id": b.id,
            "title": b.title,
            "document_id": b.document_id,
            "count": len(b.items),
            "created_at": b.created_at,
        }
        for b in books
    ]


@router.get("/answer-books/{book_id}")
async def get_book(book_id: int, db: AsyncSession = Depends(get_db)):
    book = await db.scalar(
        select(AnswerBook).options(selectinload(AnswerBook.items)).where(AnswerBook.id == book_id)
    )
    if book is None:
        raise HTTPException(status_code=404, detail="答案册不存在")

    pids = [it.problem_id for it in book.items if it.problem_id]
    problems = (
        {p.id: p for p in (await db.scalars(select(Problem).where(Problem.id.in_(pids)))).all()}
        if pids
        else {}
    )
    wrong_rows = (
        (
            await db.execute(
                select(WrongProblem.problem_id, WrongProblem.created_at).where(
                    WrongProblem.problem_id.in_(pids)
                )
            )
        ).all()
        if pids
        else []
    )
    wrong_ids = {row[0] for row in wrong_rows}
    # 「本次」加入错题集：错题记录晚于本答案册生成时间
    recent_ids: set[int] = set()
    for pid, created in wrong_rows:
        if pid is None or created is None:
            continue
        if book.created_at is None or created >= book.created_at:
            recent_ids.add(pid)

    items = [
        {
            "id": it.id,
            "seq": it.seq,
            "problem_id": it.problem_id,
            "content": it.content or (problems[it.problem_id].content if it.problem_id and it.problem_id in problems else None),
            "answer": it.answer,
            "analysis": it.analysis,
            "source": it.source,
            "is_wrong": it.problem_id in wrong_ids,
            "is_wrong_recent": it.problem_id in recent_ids,
        }
        for it in book.items
    ]
    return {
        "id": book.id,
        "title": book.title,
        "document_id": book.document_id,
        "created_at": book.created_at,
        "items": items,
    }


@router.get("/wrong-problems")
async def list_wrong(db: AsyncSession = Depends(get_db)):
    rows = list((await db.scalars(select(WrongProblem).order_by(WrongProblem.id.desc()))).all())
    pids = [r.problem_id for r in rows]
    problems = (
        {p.id: p for p in (await db.scalars(select(Problem).where(Problem.id.in_(pids)))).all()}
        if pids
        else {}
    )
    return [
        {
            "problem_id": r.problem_id,
            "created_at": r.created_at,
            "content": problems[r.problem_id].content if r.problem_id in problems else None,
            "answer": problems[r.problem_id].answer if r.problem_id in problems else None,
        }
        for r in rows
    ]


@router.post("/wrong-problems/{problem_id}")
async def add_wrong(problem_id: int, db: AsyncSession = Depends(get_db)):
    if await db.get(Problem, problem_id) is None:
        raise HTTPException(status_code=404, detail="题目不存在")
    existing = await db.scalar(
        select(WrongProblem).where(WrongProblem.problem_id == problem_id)
    )
    if existing is None:
        db.add(WrongProblem(problem_id=problem_id))
        await db.commit()
    return {"ok": True}


@router.delete("/wrong-problems/{problem_id}", status_code=204)
async def remove_wrong(problem_id: int, db: AsyncSession = Depends(get_db)):
    existing = await db.scalar(
        select(WrongProblem).where(WrongProblem.problem_id == problem_id)
    )
    if existing is not None:
        await db.delete(existing)
        await db.commit()

@router.delete("/answer-books/{book_id}", status_code=204)
async def delete_book(book_id: int, db: AsyncSession = Depends(get_db)):
    book = await db.get(AnswerBook, book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="答案册不存在")
    await db.execute(delete(AnswerBookItem).where(AnswerBookItem.book_id == book_id))
    await db.execute(delete(AnswerBook).where(AnswerBook.id == book_id))
    await db.commit()
class BulkDeleteIn(BaseModel):
    ids: list[int]


@router.post("/answer-books/bulk-delete")
async def bulk_delete_books(data: BulkDeleteIn, db: AsyncSession = Depends(get_db)):
    if not data.ids:
        return {"deleted": 0}
    await db.execute(delete(AnswerBookItem).where(AnswerBookItem.book_id.in_(data.ids)))
    res = await db.execute(delete(AnswerBook).where(AnswerBook.id.in_(data.ids)))
    await db.commit()
    return {"deleted": res.rowcount or 0}

class AnswerBookCheck(BaseModel):
    wrong_problem_ids: list[int] = []


@router.post("/answer-books/{book_id}/check")
async def check_answer_book(
    book_id: int, data: AnswerBookCheck, db: AsyncSession = Depends(get_db)
):
    """核对提交：整卷每题 done_count+1；勾错的 wrong_count+1 并入错题本；试卷答案册再给 paper.done_count+1。"""
    book = await db.scalar(
        select(AnswerBook).options(selectinload(AnswerBook.items)).where(AnswerBook.id == book_id)
    )
    if book is None:
        raise HTTPException(status_code=404, detail="答案册不存在")

    pids = [it.problem_id for it in book.items if it.problem_id]
    wrong = set(data.wrong_problem_ids)
    wrong_pids = [pid for pid in pids if pid in wrong]

    if pids:
        await db.execute(
            update(Problem)
            .where(Problem.id.in_(pids))
            .values(done_count=func.coalesce(Problem.done_count, 0) + 1)
        )
    if wrong_pids:
        await db.execute(
            update(Problem)
            .where(Problem.id.in_(wrong_pids))
            .values(wrong_count=func.coalesce(Problem.wrong_count, 0) + 1)
        )
        existing = set(
            (
                await db.scalars(
                    select(WrongProblem.problem_id).where(WrongProblem.problem_id.in_(wrong_pids))
                )
            ).all()
        )
        for pid in wrong_pids:
            if pid not in existing:
                db.add(WrongProblem(problem_id=pid))
    if book.paper_id:
        await db.execute(
            update(Paper)
            .where(Paper.id == book.paper_id)
            .values(done_count=func.coalesce(Paper.done_count, 0) + 1)
        )
    await db.commit()
    return {"checked": len(pids), "wrong": len(wrong_pids), "paper_id": book.paper_id}