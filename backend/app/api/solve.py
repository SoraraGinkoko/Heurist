from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Problem, SolveRecord, Technique
from app.services import problems as problem_service
from app.services.solve import solve_problem

router = APIRouter()


class SolveIn(BaseModel):
    problem_id: int


def _shape(
    rec: SolveRecord, problem: Problem | None, candidates: list[dict]
) -> dict:
    has_standard = bool(problem and problem.answer and problem.answer.strip())
    return {
        "record_id": rec.id,
        "problem_id": rec.problem_id,
        "content": rec.content,
        "parsed": rec.parsed,
        "identified": rec.identified,
        "used_techniques": rec.used_techniques or [],
        "no_strategy": rec.no_strategy,
        "steps": rec.steps,
        "answer": rec.answer,
        "self_check": rec.self_check,
        "confidence": rec.confidence,
        "candidates": candidates,
        "standard_answer": problem.answer if problem else None,
        "standard_analysis": problem.analysis if problem else None,
        "has_standard_answer": has_standard,
        "solution_source": problem.solution_source if problem else None,
        "created_at": rec.created_at,
    }


@router.post("")
async def solve_endpoint(data: SolveIn, db: AsyncSession = Depends(get_db)):
    problem = await problem_service.get_problem(db, data.problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="题目不存在")
    return await solve_problem(db, problem)


@router.get("/{problem_id}/latest")
async def latest_solve(problem_id: int, db: AsyncSession = Depends(get_db)):
    """读取该题最近一次解题记录（没有就返回 null）。"""
    rec = await db.scalar(
        select(SolveRecord)
        .where(SolveRecord.problem_id == problem_id)
        .order_by(SolveRecord.id.desc())
        .limit(1)
    )
    if rec is None:
        return None
    problem = await problem_service.get_problem(db, problem_id)
    tech_ids = rec.used_techniques or []
    techs = (
        list((await db.scalars(select(Technique).where(Technique.id.in_(tech_ids)))).all())
        if tech_ids
        else []
    )
    candidates = [{"id": t.id, "name": t.name, "level": t.level} for t in techs]
    return _shape(rec, problem, candidates)
