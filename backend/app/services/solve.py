"""解题引擎 S1：识别 → 检索策略 → 按策略解 → 记录。"""
import logging
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Problem, Technique
from app.models.associations import problem_knowledge_points, problem_question_types
from app.models.solve import SolveRecord
from app.services.llm import chat_json
from app.services.prompt import SOLVE_PROMPT, build_solve_user_prompt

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

    # 显式查关联 id，避免异步 lazy load（greenlet 错误）
    kp_ids: set[int] = set()
    qt_ids: set[int] = set()
    if problem.id is not None:
        kp_ids = set(
            (
                await db.scalars(
                    select(problem_knowledge_points.c.knowledge_point_id).where(
                        problem_knowledge_points.c.problem_id == problem.id
                    )
                )
            ).all()
        )
        qt_ids = set(
            (
                await db.scalars(
                    select(problem_question_types.c.question_type_id).where(
                        problem_question_types.c.problem_id == problem.id
                    )
                )
            ).all()
        )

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


async def solve_problem(db: AsyncSession, problem: Problem) -> dict:
    strategies = await retrieve_strategies(db, problem)
    briefs = [_brief(t) for t in strategies]

    # 确定性正规化原文（不依赖模型解析，避免作用域被改错）
    parsed_text = normalize_exponent_scope(problem.content) or problem.content

    messages = [
        {"role": "system", "content": SOLVE_PROMPT},
        {"role": "user", "content": build_solve_user_prompt(parsed_text, briefs)},
    ]
    data = await chat_json(messages, purpose="solve")
    if not isinstance(data, dict):
        data = {}

    pid = problem.id
    pcontent = problem.content
    panswer = problem.answer
    panalysis = problem.analysis
    psource = problem.solution_source

    record = SolveRecord(
        problem_id=pid,
        content=pcontent,
        parsed=parsed_text,
        identified=data.get("identified"),
        used_techniques=data.get("used_techniques") or [],
        no_strategy=bool(data.get("no_strategy")),
        steps=data.get("steps"),
        answer=data.get("answer"),
        self_check=data.get("check"),
        confidence=float(data.get("confidence") or 0),
    )
    db.add(record)
    await db.flush()
    record_id = record.id

    result = {
        "record_id": record_id,
        "problem_id": pid,
        "content": pcontent,
        "parsed": parsed_text,
        "identified": data.get("identified"),
        "used_techniques": data.get("used_techniques") or [],
        "no_strategy": bool(data.get("no_strategy")),
        "steps": data.get("steps"),
        "answer": data.get("answer"),
        "self_check": data.get("check"),
        "confidence": float(data.get("confidence") or 0),
        "candidates": briefs,
        "standard_answer": panswer,
        "standard_analysis": panalysis,
        "has_standard_answer": bool(panswer and panswer.strip()),
        "solution_source": psource,
    }
    # 回写题目：AI 解出的答案落库，避免每次生成答案册都重解
    if data.get("answer"):
        problem.answer = data.get("answer")
        if data.get("steps"):
            problem.analysis = data.get("steps")
        problem.solution_source = "ai"
        db.add(problem)

    await db.commit()
    logger.info("solved problem %s (no_strategy=%s)", pid, result["no_strategy"])
    return result
