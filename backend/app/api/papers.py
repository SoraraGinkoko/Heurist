"""组卷：练习卷的增删改查 + 生成空白卷 / 答案册。"""
import asyncio
import logging
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db import SessionLocal, get_db
from app.services.task_store import TASKS as _TASK_STORE
from app.models import Paper, PaperItem, Problem
from app.schemas.paper import PaperAddItems, PaperCreate, PaperRename

logger = logging.getLogger("papers")
router = APIRouter()

_TASKS = _TASK_STORE


async def _load_paper(db: AsyncSession, paper_id: int) -> Paper | None:
    return await db.scalar(
        select(Paper).options(selectinload(Paper.items)).where(Paper.id == paper_id)
    )


def _summary(p: Paper) -> dict:
    return {
        "id": p.id,
        "title": p.title,
        "count": len(p.items),
        "done_count": p.done_count or 0,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


@router.get("")
async def list_papers(db: AsyncSession = Depends(get_db)):
    papers = list(
        (
            await db.scalars(
                select(Paper).options(selectinload(Paper.items)).order_by(Paper.id.desc())
            )
        ).all()
    )
    return [_summary(p) for p in papers]


@router.post("")
async def create_paper(data: PaperCreate, db: AsyncSession = Depends(get_db)):
    ids = list(dict.fromkeys(data.problem_ids))
    if not ids:
        raise HTTPException(status_code=400, detail="试卷至少要有 1 道题")
    existing = set((await db.scalars(select(Problem.id).where(Problem.id.in_(ids)))).all())
    ids = [i for i in ids if i in existing]
    if not ids:
        raise HTTPException(status_code=400, detail="题目不存在")
    title = (data.title or "").strip() or f"练习卷 {datetime.now():%m-%d %H:%M}"
    paper = Paper(title=title)
    db.add(paper)
    await db.flush()
    for seq, pid in enumerate(ids, 1):
        db.add(PaperItem(paper_id=paper.id, problem_id=pid, seq=seq))
    await db.commit()
    return {"id": paper.id}


@router.get("/{paper_id}")
async def get_paper(paper_id: int, db: AsyncSession = Depends(get_db)):
    paper = await _load_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    items = [
        {
            "id": it.id,
            "seq": it.seq,
            "problem_id": it.problem_id,
            "content": it.problem.content if it.problem else None,
            "source_name": it.problem.source_name if it.problem else None,
            "answer": it.problem.answer if it.problem else None,
        }
        for it in paper.items
    ]
    # 已生成过的 PDF / 答案册要能刷新后继续访问
    from app.models import AnswerBook

    latest_book = await db.scalar(
        select(AnswerBook.id)
        .where(AnswerBook.paper_id == paper_id)
        .order_by(AnswerBook.id.desc())
        .limit(1)
    )
    blank_pdf = (
        f"/static/papers/paper_{paper_id}_blank.pdf"
        if (Path("data") / "papers" / f"paper_{paper_id}_blank.pdf").exists()
        else None
    )
    answer_pdf = (
        f"/static/answers/paper_{paper_id}.pdf"
        if (Path("data") / "answers" / f"paper_{paper_id}.pdf").exists()
        else None
    )
    return {
        **_summary(paper),
        "items": items,
        "answer_book_id": latest_book,
        "blank_pdf": blank_pdf,
        "answer_pdf": answer_pdf,
    }


@router.patch("/{paper_id}")
async def rename_paper(paper_id: int, data: PaperRename, db: AsyncSession = Depends(get_db)):
    paper = await db.get(Paper, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    paper.title = (data.title or "").strip() or paper.title
    await db.commit()
    return {"ok": True}


@router.delete("/{paper_id}")
async def delete_paper(paper_id: int, db: AsyncSession = Depends(get_db)):
    paper = await db.get(Paper, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    await db.delete(paper)
    await db.commit()
    return {"ok": True}


@router.post("/{paper_id}/items")
async def add_items(paper_id: int, data: PaperAddItems, db: AsyncSession = Depends(get_db)):
    paper = await _load_paper(db, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    have = {it.problem_id for it in paper.items}
    seq = max((it.seq for it in paper.items), default=0)
    added = 0
    for pid in dict.fromkeys(data.problem_ids):
        if pid in have:
            continue
        have.add(pid)
        seq += 1
        db.add(PaperItem(paper_id=paper_id, problem_id=pid, seq=seq))
        added += 1
    await db.commit()
    return {"added": added, "count": len(have)}


@router.delete("/{paper_id}/items/{item_id}")
async def remove_item(paper_id: int, item_id: int, db: AsyncSession = Depends(get_db)):
    item = await db.get(PaperItem, item_id)
    if item is None or item.paper_id != paper_id:
        raise HTTPException(status_code=404, detail="试题不存在")
    await db.delete(item)
    await db.commit()
    return {"ok": True}


# ---------- 生成空白卷 ----------


async def _run_blank_pdf(task_id: str, paper_id: int) -> None:
    task = _TASKS[task_id]
    try:
        from app.services.pdf_book import build_blank_paper

        async with SessionLocal() as db:
            paper = await _load_paper(db, paper_id)
            if paper is None:
                raise ValueError("试卷不存在")
            items = [
                {"index": i, "content": it.problem.content if it.problem else ""}
                for i, it in enumerate(paper.items, 1)
            ]
            title = paper.title

        task["stage"] = "排版中…"
        data = build_blank_paper(title, items)
        out = Path("data") / "papers" / f"paper_{paper_id}_blank.pdf"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        task["pdf_url"] = f"/static/papers/paper_{paper_id}_blank.pdf"
        task["count"] = len(items)
        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = "完成"
    except Exception as e:  # noqa: BLE001
        logger.exception("生成空白卷失败")
        task["status"] = "error"
        task["error"] = str(e)


# ---------- 生成答案册 ----------


async def _run_paper_answer_book(task_id: str, paper_id: int) -> None:
    task = _TASKS[task_id]
    try:
        from app.models import AnswerBook, AnswerBookItem
        from app.services.answer_resolve import resolve_answer
        from app.services.pdf_book import build_answer_book

        async with SessionLocal() as db:
            paper = await _load_paper(db, paper_id)
            if paper is None:
                raise ValueError("试卷不存在")
            total = len(paper.items)
            task["total"] = total
            entries: list[dict] = []
            for i, it in enumerate(paper.items, 1):
                task["stage"] = f"解析第 {i}/{total} 题"
                task["progress"] = int(100 * (i - 1) / max(1, total))
                p = it.problem
                if p is None:
                    continue
                r = await resolve_answer(db, p)
                label = {
                    "problem": "原题答案",
                    "bank": f"题库 #{r.get('matched_id')}",
                    "ai": "AI 策略解",
                }.get(r.get("source"), str(r.get("source")))
                entries.append(
                    {
                        "index": i,
                        "problem_id": p.id,
                        "content": p.content,
                        "answer": r.get("answer"),
                        "analysis": r.get("analysis"),
                        "source": r.get("source"),
                        "source_label": label,
                    }
                )

            book = AnswerBook(paper_id=paper_id, title=paper.title)
            db.add(book)
            await db.flush()
            for e in entries:
                db.add(
                    AnswerBookItem(
                        book_id=book.id,
                        seq=e["index"],
                        problem_id=e["problem_id"],
                        content=e["content"],
                        answer=e["answer"],
                        analysis=e["analysis"],
                        source=e["source"],
                    )
                )
            await db.commit()
            book_id = book.id
            title = paper.title

        data = build_answer_book(title, entries)
        out = Path("data") / "answers" / f"paper_{paper_id}.pdf"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        task["pdf_url"] = f"/static/answers/paper_{paper_id}.pdf"
        task["book_id"] = book_id
        task["count"] = len(entries)
        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = "完成"
    except Exception as e:  # noqa: BLE001
        logger.exception("生成试卷答案册失败")
        task["status"] = "error"
        task["error"] = str(e)


@router.post("/{paper_id}/blank-pdf-async")
async def blank_pdf_async(paper_id: int, db: AsyncSession = Depends(get_db)):
    if await db.get(Paper, paper_id) is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    task_id = uuid.uuid4().hex
    _TASKS[task_id] = {
        "status": "running",
        "progress": 0,
        "stage": "准备中…",
        "total": 0,
        "pdf_url": None,
        "count": 0,
        "error": None,
    }
    asyncio.create_task(_run_blank_pdf(task_id, paper_id))
    return {"task_id": task_id}


@router.post("/{paper_id}/answer-book-async")
async def paper_answer_book_async(paper_id: int, db: AsyncSession = Depends(get_db)):
    if await db.get(Paper, paper_id) is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    task_id = uuid.uuid4().hex
    _TASKS[task_id] = {
        "status": "running",
        "progress": 0,
        "stage": "准备中…",
        "total": 0,
        "pdf_url": None,
        "count": 0,
        "error": None,
    }
    asyncio.create_task(_run_paper_answer_book(task_id, paper_id))
    return {"task_id": task_id}


@router.get("/{paper_id}/task/{task_id}")
async def paper_task_progress(paper_id: int, task_id: str):
    task = _TASKS.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task
