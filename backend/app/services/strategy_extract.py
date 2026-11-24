"""从一道题的解析中提取候选策略；批量分析；以及把多个案例重新归纳成更成熟的策略。"""
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Problem, Technique
from app.services.llm import chat_json
from app.services.prompt import (
    STRATEGY_EXTRACT_PROMPT,
    STRATEGY_RESYNTHESIZE_PROMPT,
    build_resynthesize_user_prompt,
    build_strategy_user_prompt,
)

logger = logging.getLogger("strategy")


def _analysis_text(problem: Problem) -> str:
    parts: list[str] = []
    if problem.analysis:
        parts.append(problem.analysis)
    for s in problem.solutions:
        if s.content and s.content.strip():
            parts.append(s.content)
    return "\n\n".join(parts)


async def extract_from_problem(
    problem: Problem, existing_names: list[str] | None = None
) -> list[dict]:
    """分析题目解析，返回候选策略列表（含 scope 分类与 matched_strategy）。"""
    analysis = _analysis_text(problem)
    if not analysis.strip():
        return []

    messages = [
        {"role": "system", "content": STRATEGY_EXTRACT_PROMPT},
        {
            "role": "user",
            "content": build_strategy_user_prompt(problem.content, analysis, existing_names),
        },
    ]
    data = await chat_json(messages)
    strategies = data.get("strategies", []) if isinstance(data, dict) else []
    logger.info("problem %s -> %d candidate strategies", problem.id, len(strategies))
    return strategies


async def extract_and_apply(
    db: AsyncSession, problem: Problem, existing: list[Technique]
) -> dict:
    """对一道题提取策略并应用：同一方法只追加案例，否则新建候选。

    不 commit，由调用方决定提交时机；新建的策略会追加到 existing 供后续匹配。
    """
    by_name = {t.name: t for t in existing}
    candidates = await extract_from_problem(problem, [t.name for t in existing])

    created: list[Technique] = []
    merged: list[dict] = []
    skipped: list[dict] = []
    for c in candidates:
        name = (c.get("name") or "").strip()
        scope = c.get("scope") or ""
        if not name or scope == "only_this":
            skipped.append(
                {"name": c.get("name"), "scope": scope, "reason": c.get("scope_reason")}
            )
            continue

        matched_name = c.get("matched_strategy")
        target = by_name.get(matched_name) if matched_name else None
        if target is not None:
            if problem not in target.problems:
                target.problems.append(problem)
            merged.append({"id": target.id, "name": target.name})
            continue

        technique = Technique(
            name=name,
            category="通用方法" if scope == "general" else "特定技巧",
            recognition_features=c.get("recognition_features"),
            applicability_conditions=c.get("applicability_conditions"),
            core_strategy=c.get("core_strategy"),
            steps=c.get("steps"),
            pitfalls=c.get("pitfalls"),
            review_status="pending_review",
        )
        technique.problems = [problem]
        technique.knowledge_points = problem.knowledge_points
        technique.question_types = problem.question_types
        db.add(technique)
        created.append(technique)
        existing.append(technique)
        by_name[name] = technique

    return {"created": created, "merged": merged, "skipped": skipped}


def _strategy_lines(t: Technique) -> str:
    return f"""名称：{t.name}
类别：{t.category or "（无）"}
识别特征：{t.recognition_features or "（无）"}
适用条件：{t.applicability_conditions or "（无）"}
核心做法：{t.core_strategy or "（无）"}
步骤：{t.steps or "（无）"}
易错点：{t.pitfalls or "（无）"}"""


async def resynthesize(
    strategy: Technique, problems: list[Problem], total_count: int | None = None
) -> dict:
    """加权增量精炼：当前版本是高权重先验，新案例低权重，只做最小必要修正。"""
    total = total_count if total_count is not None else len(problems)
    sample = problems[-6:] if len(problems) > 6 else problems
    cases_parts: list[str] = []
    for i, p in enumerate(sample, 1):
        analysis = _analysis_text(p)
        cases_parts.append(f"### 案例{i}（题目#{p.id}）\n【题目】{p.content}\n【解析】{analysis}")
    cases = "\n\n".join(cases_parts)

    messages = [
        {"role": "system", "content": STRATEGY_RESYNTHESIZE_PROMPT},
        {
            "role": "user",
            "content": build_resynthesize_user_prompt(_strategy_lines(strategy), cases, total),
        },
    ]
    data = await chat_json(messages)
    return data if isinstance(data, dict) else {}
