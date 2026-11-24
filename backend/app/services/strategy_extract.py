"""从一道题的解析中提取候选策略；批量分析；以及把多个案例重新归纳成更成熟的策略。"""
import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Problem, Technique, TechniqueEvidence
from app.services.llm import chat_json
from app.services.prompt import (
    STRATEGY_EXTRACT_PROMPT,
    STRATEGY_RESYNTHESIZE_PROMPT,
    STRATEGY_REVIEW_PROMPT,
    build_resynthesize_user_prompt,
    build_review_user_prompt,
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
    db: AsyncSession, problem: Problem, existing: list[Technique], auto_review: bool = False
) -> dict:
    """对一道题提取策略并应用：同一方法只追加案例，否则新建候选。

    不 commit，由调用方决定提交时机；新建的策略会追加到 existing 供后续匹配。
    """
    # 信任边界：要有可信的解法（解析/solutions），且不是 AI 生成的
    if (problem.solution_source or "") == "ai":
        return {
            "created": [],
            "merged": [],
            "skipped": [{"reason": "答案由本系统生成，不能作为策略材料"}],
        }
    if not _analysis_text(problem).strip():
        return {"created": [], "merged": [], "skipped": [{"reason": "无解析，无法分析"}]}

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
            db.add(
                TechniqueEvidence(
                    technique_id=target.id,
                    evidence_type="problem",
                    question_id=problem.id,
                    weight=1.0,
                    evidence_role="supporting",
                    review_status="confirmed",
                )
            )
            merged.append({"id": target.id, "name": target.name})
            continue

        technique = Technique(
            name=name,
            level="general" if scope == "general" else "specific",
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
        await db.flush()
        db.add(
            TechniqueEvidence(
                technique_id=technique.id,
                evidence_type="problem",
                question_id=problem.id,
                weight=1.0,
                evidence_role="supporting",
                review_status="confirmed",
            )
        )
        created.append(technique)
        existing.append(technique)
        by_name[name] = technique
        if auto_review:
            review = await review_strategy(technique, [problem])
            apply_review_verdict(technique, review)

    # 只要有解析就标记为「已做策略分析」（含 0 条候选，表示"分析过但没有可提取的策略"）
    if _analysis_text(problem).strip():
        problem.strategy_analyzed = True
        problem.strategy_analyzed_at = datetime.now(timezone.utc)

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
    data = await chat_json(messages, purpose="resynthesize")
    return data if isinstance(data, dict) else {}


async def review_strategy(strategy: Technique, problems: list[Problem]) -> dict:
    """AI 审核：判断策略是否值得入库，返回 verdict/confidence/reason。"""
    cases_parts: list[str] = []
    for i, p in enumerate(problems, 1):
        analysis = _analysis_text(p)
        cases_parts.append(f"### 案例{i}（题目#{p.id}）\n【题目】{p.content}\n【解析】{analysis}")
    cases = "\n\n".join(cases_parts)

    messages = [
        {"role": "system", "content": STRATEGY_REVIEW_PROMPT},
        {"role": "user", "content": build_review_user_prompt(_strategy_lines(strategy), cases)},
    ]
    data = await chat_json(messages, purpose="review")
    return data if isinstance(data, dict) else {}


def apply_review_verdict(strategy: Technique, result: dict, threshold: float = 0.7) -> str:
    """按 AI 结论更新审核状态：高置信 approve/reject 直接落定，否则留人工。"""
    verdict = result.get("verdict")
    try:
        confidence = float(result.get("confidence") or 0)
    except (TypeError, ValueError):
        confidence = 0.0
    if verdict == "approve" and confidence >= threshold:
        strategy.review_status = "approved"
    elif verdict == "reject" and confidence >= threshold:
        strategy.review_status = "rejected"
    else:
        strategy.review_status = "pending_review"
    return strategy.review_status
