from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.schemas.problem import ProblemCreate, ProblemListOut, ProblemOut, ProblemUpdate
from app.services import problems as problem_service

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
    )
    return {"total": total, "items": items}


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
