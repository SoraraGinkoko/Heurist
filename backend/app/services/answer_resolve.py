"""解析一道题的答案：优先查题库（同题有答案直接用），否则用策略库解。"""
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Problem
from app.services.dedup import hamming, normalize, simhash
from app.services.solve import solve_problem

logger = logging.getLogger("answers")


async def find_bank_match_by_content(
    db: AsyncSession,
    content: str,
    exclude_ids: set[int] | None = None,
    max_hamming: int = 10,
) -> Problem | None:
    """按题干内容在题库里找同题：精确归一化 > 语义向量 > SimHash。"""
    from app.services import embedding

    target = normalize(content)
    if not target:
        return None
    target_hash = simhash(target)

    q = select(Problem)
    if exclude_ids:
        q = q.where(Problem.id.notin_(exclude_ids))
    candidates = list((await db.scalars(q)).all())

    # 1. 归一化精确相同（优先带答案）
    exact: list[tuple[int, int, Problem]] = []
    for c in candidates:
        if c.content and normalize(c.content) == target:
            has_answer = 0 if (c.answer and c.answer.strip()) else 1
            exact.append((has_answer, 0, c))
    if exact:
        exact.sort(key=lambda x: (x[0], x[1]))
        return exact[0][2]

    # 2. 语义向量（实质查重）
    if embedding.available():
        qv = embedding.embed_one(content)
        if qv is not None:
            sem: list[tuple[int, float, Problem]] = []
            for c in candidates:
                if not c.content:
                    continue
                cv = embedding.get_cached(c.id)
                if cv is None:
                    cv = embedding.embed_one(c.content)
                    if cv is not None:
                        embedding.set_cached(c.id, cv)
                if cv is None:
                    continue
                sim = embedding.cosine(qv, cv)
                if sim >= embedding.threshold():
                    has_answer = 0 if (c.answer and c.answer.strip()) else 1
                    sem.append((has_answer, -sim, c))
            if sem:
                sem.sort(key=lambda x: (x[0], x[1]))
                return sem[0][2]

    # 3. SimHash 兜底
    scored: list[tuple[int, int, Problem]] = []
    for c in candidates:
        if not c.content:
            continue
        dist = hamming(target_hash, simhash(normalize(c.content)))
        if dist > max_hamming:
            continue
        has_answer = 0 if (c.answer and c.answer.strip()) else 1
        scored.append((has_answer, dist, c))

    scored.sort(key=lambda x: (x[0], x[1]))
    return scored[0][2] if scored else None


async def find_bank_match(
    db: AsyncSession, problem: Problem, max_hamming: int = 10
) -> Problem | None:
    """在题库里找同一道题（排除自己）。"""
    exclude = {problem.id} if problem.id is not None else None
    return await find_bank_match_by_content(db, problem.content, exclude, max_hamming)


async def resolve_answer(db: AsyncSession, problem: Problem) -> dict:
    """返回 {source, answer, analysis, ...}：
    1) 题目自己有答案 → problem
    2) 题库里有同题且带答案 → bank
    3) 否则用策略库解 → ai
    """
    # 1. 自己就有答案
    if problem.answer and problem.answer.strip():
        return {
            "problem_id": problem.id,
            "source": "problem",
            "matched_id": problem.id,
            "answer": problem.answer,
            "analysis": problem.analysis,
        }

    # 2. 题库里有同题且带答案
    match = await find_bank_match(db, problem)
    if match is not None and match.answer and match.answer.strip():
        logger.info("problem %s -> bank answer from #%s", problem.id, match.id)
        return {
            "problem_id": problem.id,
            "source": "bank",
            "matched_id": match.id,
            "answer": match.answer,
            "analysis": match.analysis,
        }

    # 3. 策略库解
    solved = await solve_problem(db, problem)
    return {
        "problem_id": problem.id,
        "source": "ai",
        "matched_id": match.id if match is not None else None,
        "answer": solved.get("answer"),
        "analysis": solved.get("steps"),
        "parsed": solved.get("parsed"),
        "self_check": solved.get("self_check"),
        "used_techniques": solved.get("used_techniques"),
        "no_strategy": solved.get("no_strategy"),
    }
