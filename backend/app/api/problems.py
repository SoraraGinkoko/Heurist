import asyncio
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionLocal, get_db
from app.models import Chapter, Problem
from app.schemas.problem import ProblemCreate, ProblemListOut, ProblemOut, ProblemUpdate
from app.services import problems as problem_service
from app.services.dedup import find_duplicate_groups, group_similarity

router = APIRouter()


@router.get("", response_model=ProblemListOut)
async def list_problems(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = None,
    subject_id: int | None = None,
    chapter_id: int | None = None,
    knowledge_point_id: int | None = None,
    question_type_id: int | None = None,
    difficulty: int | None = Query(None, ge=1, le=5),
    review_status: str | None = None,
    is_favorite: bool | None = None,
    strategy_analyzed: bool | None = None,
    has_answer: bool | None = None,
    strategy_status: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    total, items = await problem_service.list_problems(
        db,
        page=page,
        page_size=page_size,
        q=q,
        subject_id=subject_id,
        chapter_id=chapter_id,
        knowledge_point_id=knowledge_point_id,
        question_type_id=question_type_id,
        difficulty=difficulty,
        review_status=review_status,
        is_favorite=is_favorite,
        strategy_analyzed=strategy_analyzed,
        has_answer=has_answer,
        strategy_status=strategy_status,
    )
    return {"total": total, "items": items}


@router.get("/duplicates")
async def list_duplicates(
    max_hamming: int = Query(3, ge=0, le=16),
    db: AsyncSession = Depends(get_db),
):
    """纯算法扫描题库中的重复/近似重复题（不调用 AI）。"""
    problems = list((await db.scalars(select(Problem).order_by(Problem.id))).all())
    items = [
        {
            "id": p.id,
            "content": p.content,
            "source_name": p.source_name,
            "review_status": p.review_status,
            "created_at": p.created_at,
        }
        for p in problems
    ]
    groups = find_duplicate_groups(items, max_hamming=max_hamming)
    return {
        "total": len(items),
        "groups": [
            {"similarity": group_similarity(g, items), "problems": [items[i] for i in g]}
            for g in groups
        ],
    }


class DedupeDeleteIn(BaseModel):
    problem_ids: list[int]


@router.post("/dedupe/delete")
async def dedupe_delete(data: DedupeDeleteIn, db: AsyncSession = Depends(get_db)):
    deleted = 0
    for pid in data.problem_ids:
        problem = await problem_service.get_problem(db, pid)
        if problem is None:
            continue
        await problem_service.delete_problem(db, problem)
        deleted += 1
    return {"deleted": deleted}


@router.get("/{problem_id}", response_model=ProblemOut)
async def get_problem(problem_id: int, db: AsyncSession = Depends(get_db)):
    problem = await problem_service.get_problem(db, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="题目不存在")
    return problem


@router.post("", response_model=ProblemOut, status_code=201)
async def create_problem(data: ProblemCreate, db: AsyncSession = Depends(get_db)):
    return await problem_service.create_problem(db, data)


@router.put("/{problem_id}", response_model=ProblemOut)
async def update_problem(problem_id: int, data: ProblemUpdate, db: AsyncSession = Depends(get_db)):
    problem = await problem_service.get_problem(db, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="题目不存在")
    return await problem_service.update_problem(db, problem, data)


@router.delete("/{problem_id}", status_code=204)
async def delete_problem(problem_id: int, db: AsyncSession = Depends(get_db)):
    problem = await problem_service.get_problem(db, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="题目不存在")
    await problem_service.delete_problem(db, problem)


_CLASSIFY_TASKS: dict[str, dict] = {}


async def _run_classify(task_id: str) -> None:
    task = _CLASSIFY_TASKS[task_id]
    try:
        from app.services.classify import classify_batch

        async with SessionLocal() as db:
            chapters = list(
                (await db.scalars(select(Chapter).order_by(Chapter.sort_order))).all()
            )
            problems = list(
                (await db.scalars(select(Problem).where(Problem.chapter_id.is_(None)))).all()
            )
            total = len(problems)
            task["total"] = total
            by_name = {c.name: c for c in chapters}
            updated = 0

            for i in range(0, total, 10):
                batch = problems[i : i + 10]
                task["stage"] = f"分类 {min(i + 10, total)}/{total}"
                task["progress"] = int(100 * i / max(1, total))
                items = await classify_batch(batch, [c.name for c in chapters])
                for it in items:
                    chap_name = (it.get("chapter") or "").strip()
                    c = by_name.get(chap_name)
                    if c is None:
                        continue
                    p = next((x for x in batch if x.id == it.get("id")), None)
                    if p is None:
                        continue
                    p.chapter_id = c.id
                    p.subject_id = c.subject_id
                    updated += 1
                await db.commit()

        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = "完成"
        task["result"] = {"updated": updated, "total": total}
    except Exception as e:  # noqa: BLE001
        task["status"] = "error"
        task["error"] = str(e)


@router.post("/classify-chapters-async")
async def classify_chapters_async():
    task_id = uuid.uuid4().hex
    _CLASSIFY_TASKS[task_id] = {
        "status": "running",
        "progress": 0,
        "stage": "准备中…",
        "total": 0,
        "result": None,
        "error": None,
    }
    asyncio.create_task(_run_classify(task_id))
    return {"task_id": task_id}


@router.get("/classify-chapters/progress/{task_id}")
async def classify_chapters_progress(task_id: str):
    task = _CLASSIFY_TASKS.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task
