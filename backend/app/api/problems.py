from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import AnswerBookItem, Problem, WrongProblem
from app.schemas.problem import ProblemCreate, ProblemListOut, ProblemOut, ProblemUpdate
from app.services import problems as problem_service
from app.services.dedup import find_duplicate_groups, group_similarity

router = APIRouter()


@router.get("", response_model=ProblemListOut)
async def list_problems(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = None,
    source_name: str | None = None,
    subject_id: int | None = None,
    chapter_id: int | None = None,
    knowledge_point_id: int | None = None,
    question_type_id: int | None = None,
    difficulty: int | None = Query(None, ge=1, le=5),
    review_status: str | None = None,
    is_favorite: bool | None = None,
    strategy_analyzed: bool | None = None,
    has_answer: bool | None = None,
    wrong: bool | None = None,
    strategy_status: str | None = None,
    sort: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    total, items = await problem_service.list_problems(
        db,
        page=page,
        page_size=page_size,
        q=q,
        source_name=source_name,
        subject_id=subject_id,
        chapter_id=chapter_id,
        knowledge_point_id=knowledge_point_id,
        question_type_id=question_type_id,
        difficulty=difficulty,
        review_status=review_status,
        is_favorite=is_favorite,
        strategy_analyzed=strategy_analyzed,
        has_answer=has_answer,
        wrong=wrong,
        strategy_status=strategy_status,
        sort=sort,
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
    from app.services.dedup import hamming, normalize, simhash

    deleted = 0
    to_delete = set(data.problem_ids)
    remaining = (
        await db.execute(select(Problem.id, Problem.content).where(Problem.id.notin_(to_delete)))
    ).all()

    for pid in data.problem_ids:
        problem = await problem_service.get_problem(db, pid)
        if problem is None:
            continue

        # 找「剩下的同题」，把错题/答案册引用迁过去，避免删完就丢
        target = normalize(problem.content or "")
        target_hash = simhash(target)
        best_id, best_dist = None, 999
        for rid, rcontent in remaining:
            rnrm = normalize(rcontent or "")
            if rnrm == target:
                best_id, best_dist = rid, 0
                break
            d = hamming(target_hash, simhash(rnrm))
            if d < best_dist:
                best_dist, best_id = d, rid
        if best_id is not None and best_dist <= 10:
            await db.execute(
                update(AnswerBookItem)
                .where(AnswerBookItem.problem_id == pid)
                .values(problem_id=best_id)
            )
            exists = await db.scalar(
                select(WrongProblem.id).where(WrongProblem.problem_id == best_id)
            )
            if exists:
                await db.execute(delete(WrongProblem).where(WrongProblem.problem_id == pid))
            else:
                await db.execute(
                    update(WrongProblem)
                    .where(WrongProblem.problem_id == pid)
                    .values(problem_id=best_id)
                )

        await problem_service.delete_problem(db, problem)
        deleted += 1
    return {"deleted": deleted}


@router.get("/sources")
async def list_sources(db: AsyncSession = Depends(get_db)):
    """列出来源与题数（主 source_name 与 problem_sources 归属的去重并集）。"""
    from app.models import ProblemSource

    pairs: set[tuple[str, int]] = set()
    for pid, name in (
        await db.execute(select(Problem.id, Problem.source_name).where(Problem.source_name.is_not(None)))
    ).all():
        if name:
            pairs.add((name, pid))
    for pid, name in (await db.execute(select(ProblemSource.problem_id, ProblemSource.source_name))).all():
        if name:
            pairs.add((name, pid))

    counts: dict[str, int] = {}
    for name, _pid in pairs:
        counts[name] = counts.get(name, 0) + 1
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"source_name": s, "count": c} for s, c in ordered]


class BulkDeleteIn(BaseModel):
    problem_ids: list[int]


@router.post("/bulk-delete")
async def bulk_delete(data: BulkDeleteIn, db: AsyncSession = Depends(get_db)):
    if not data.problem_ids:
        return {"deleted": 0}
    res = await db.execute(delete(Problem).where(Problem.id.in_(data.problem_ids)))
    await db.commit()
    return {"deleted": res.rowcount or 0}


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
