from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.services import problems as problem_service
from app.services.solve import solve_problem

router = APIRouter()


class SolveIn(BaseModel):
    problem_id: int


@router.post("")
async def solve_endpoint(data: SolveIn, db: AsyncSession = Depends(get_db)):
    problem = await problem_service.get_problem(db, data.problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="题目不存在")
    return await solve_problem(db, problem)
