"""验证答案解析三种来源：problem / bank / ai。"""
import asyncio
import sys

sys.path.insert(0, ".")

from app.db import SessionLocal  # noqa: E402
from app.models import Problem  # noqa: E402
from app.services.answer_resolve import resolve_answer  # noqa: E402
from app.services.problems import get_problem  # noqa: E402


async def main() -> None:
    async with SessionLocal() as db:
        # 1) 自己有答案 → problem
        p = await get_problem(db, 104)
        r = await resolve_answer(db, p)
        print(f"#104 -> {r['source']} answer={r.get('answer')!r}")

        # 2) 新题（不在库）但题库里有同题带答案 → bank
        clone = Problem(id=0, content=p.content, answer=None, analysis=None)
        r = await resolve_answer(db, clone)
        print(f"clone of #104 -> {r['source']} matched={r.get('matched_id')} answer={r.get('answer')!r}")

        # 3) 没答案也没同题 → ai
        p2 = await get_problem(db, 111)
        r = await resolve_answer(db, p2)
        print(f"#111 -> {r['source']} answer={r.get('answer')!r}")


if __name__ == "__main__":
    asyncio.run(main())
