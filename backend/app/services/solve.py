"""解题引擎 S1：识别 → 检索策略 → 按策略解 → 记录。"""
import logging
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Problem, Technique
from app.models.solve import SolveRecord
from app.services.llm import chat_json
from app.services.prompt import (
    SOLVE_PARSE_PROMPT,
    SOLVE_PROMPT,
    build_solve_parse_user_prompt,
    build_solve_user_prompt,
)

logger = logging.getLogger("solve")

# \ln\left[X\right]^n -> \ln\left(\left[X\right]^{n}\right)
_FUNC_BRACKET_EXP = re.compile(
    r"\\(ln|log|lg|sin|cos|tan|arcsin|arccos|arctan)\s*"
    r"\\left\[([\s\S]+?)\\right\]\^(\{[^{}]*\}|[0-9a-zA-Z])"
)


def normalize_exponent_scope(latex: str) -> str:
    """确定性兜底：函数后跟 \\left[...\\right]^n 时，把指数明确到方括号内。"""

    def repl(m: re.Match) -> str:
        fn, body, exp = m.group(1), m.group(2), m.group(3)
        if not exp.startswith("{"):
            exp = "{" + exp + "}"
        return f"\\{fn}\\left(\\left[{body}\\right]^{exp}\\right)"

    return _FUNC_BRACKET_EXP.sub(repl, latex)


async def retrieve_strategies(
    db: AsyncSession, problem: Problem, limit: int = 8
) -> list[Technique]:
    """检索候选策略：只取 approved/verified，按知识点/题型匹配 + 版本排序。"""
    stmt = (
        select(Technique)
        .options(
            selectinload(Technique.knowledge_points),
            selectinload(Technique.question_types),
        )
        .where(Technique.review_status.in_(("approved", "verified")))
    )
    strategies = list((await db.scalars(stmt)).all())

    kp_ids = {k.id for k in problem.knowledge_points}
    qt_ids = {q.id for q in problem.question_types}

    def score(t: Technique) -> int:
        s = 3 * len({k.id for k in t.knowledge_points} & kp_ids)
        s += 2 * len({q.id for q in t.question_types} & qt_ids)
        return s

    strategies.sort(key=lambda t: (score(t), t.version or 1), reverse=True)
    return strategies[:limit]


def _brief(t: Technique) -> dict:
    return {
        "id": t.id,
        "name": t.name,
        "level": t.level,
        "recognition_features": t.recognition_features,
        "applicability_conditions": t.applicability_conditions,
        "core_strategy": t.core_strategy,
        "steps": t.steps,
    }


async def parse_expression(content: str) -> dict:
    """第一段：把表达式用更明确的括号重写，确定作用范围。"""
    data = await chat_json(
        [
            {"role": "system", "content": SOLVE_PARSE_PROMPT},
            {"role": "user", "content": build_solve_parse_user_prompt(content)},
        ],
        purpose="parse",
    )
    return data if isinstance(data, dict) else {}


async def solve_problem(db: AsyncSession, problem: Problem) -> dict:
    strategies = await retrieve_strategies(db, problem)
    briefs = [_brief(t) for t in strategies]

    parsed = await parse_expression(problem.content)
    parsed_text = (parsed.get("parsed") or "").strip() or problem.content
    parsed_text = normalize_exponent_scope(parsed_text)

    messages = [
        {"role": "system", "content": SOLVE_PROMPT},
        {"role": "user", "content": build_solve_user_prompt(parsed_text, briefs)},
    ]
    data = await chat_json(messages, purpose="solve")
    if not isinstance(data, dict):
        data = {}

    record = SolveRecord(
        problem_id=problem.id,
        content=problem.content,
        parsed=parsed.get("parsed"),
        identified=data.get("identified"),
        used_techniques=data.get("used_techniques") or [],
        no_strategy=bool(data.get("no_strategy")),
        steps=data.get("steps"),
        answer=data.get("answer"),
        self_check=data.get("check"),
        confidence=float(data.get("confidence") or 0),
    )
    db.add(record)
    await db.commit()

    logger.info("solved problem %s (no_strategy=%s)", problem.id, record.no_strategy)
    has_standard = bool(problem.answer and problem.answer.strip())
    return {
        "record_id": record.id,
        "problem_id": problem.id,
        "content": problem.content,
        "parsed": record.parsed,
        "identified": record.identified,
        "used_techniques": record.used_techniques,
        "no_strategy": record.no_strategy,
        "steps": record.steps,
        "answer": record.answer,
        "self_check": record.self_check,
        "confidence": record.confidence,
        "candidates": briefs,
        "standard_answer": problem.answer,
        "standard_analysis": problem.analysis,
        "has_standard_answer": has_standard,
        "solution_source": problem.solution_source,
    }
