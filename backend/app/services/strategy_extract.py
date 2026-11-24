"""从一道题的解析中提取候选策略；以及把多个案例重新归纳成更成熟的策略。"""
import logging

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


def _strategy_lines(t: Technique) -> str:
    return f"""名称：{t.name}
类别：{t.category or "（无）"}
识别特征：{t.recognition_features or "（无）"}
适用条件：{t.applicability_conditions or "（无）"}
核心做法：{t.core_strategy or "（无）"}
步骤：{t.steps or "（无）"}
易错点：{t.pitfalls or "（无）"}"""


async def resynthesize(strategy: Technique, problems: list[Problem]) -> dict:
    """把策略当前版本 + 所有证据案例，重新归纳成更成熟的版本。"""
    cases_parts: list[str] = []
    for i, p in enumerate(problems, 1):
        analysis = _analysis_text(p)
        cases_parts.append(f"### 案例{i}（题目#{p.id}）\n【题目】{p.content}\n【解析】{analysis}")
    cases = "\n\n".join(cases_parts)

    messages = [
        {"role": "system", "content": STRATEGY_RESYNTHESIZE_PROMPT},
        {
            "role": "user",
            "content": build_resynthesize_user_prompt(_strategy_lines(strategy), cases),
        },
    ]
    data = await chat_json(messages)
    return data if isinstance(data, dict) else {}
