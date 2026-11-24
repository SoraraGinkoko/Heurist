import asyncio
import sys

sys.path.insert(0, ".")

from app.services.import_pipeline import analyze_markdown  # noqa: E402

md = open("tmp-mineru/mineru-out-dgny95wb/original.md", encoding="utf-8").read()

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import KnowledgePoint, QuestionType  # noqa: E402


async def tags():
    async with SessionLocal() as s:
        kp = list((await s.scalars(select(KnowledgePoint.name))).all())
        qt = list((await s.scalars(select(QuestionType.name))).all())
        return kp, qt


kp, qt = asyncio.run(tags())
problems = asyncio.run(analyze_markdown(md, kp, qt, batch_size=5))
print("count:", len(problems))
for i, p in enumerate(problems):
    print(f"--- #{i + 1} ---")
    print("content:", p["content"][:110])
    print("answer :", (p.get("answer") or "")[:50])
