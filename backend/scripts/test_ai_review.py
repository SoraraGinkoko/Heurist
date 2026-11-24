import asyncio
import sys

sys.path.insert(0, ".")

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db import SessionLocal
from app.models import Problem, Technique
from app.services.strategy_extract import apply_review_verdict, review_strategy


async def main():
    async with SessionLocal() as db:
        t = await db.scalar(
            select(Technique).where(Technique.id == 4).options(selectinload(Technique.problems))
        )
        print("technique:", t.id, t.name, "problems:", [p.id for p in t.problems])
        problems = list(
            (
                await db.scalars(
                    select(Problem)
                    .where(Problem.id.in_([p.id for p in t.problems]))
                    .options(selectinload(Problem.solutions))
                )
            ).all()
        )
        print("loaded:", [(p.id, len(p.solutions)) for p in problems])
        result = await review_strategy(t, problems)
        print("result:", result)
        print("status:", apply_review_verdict(t, result))


asyncio.run(main())
