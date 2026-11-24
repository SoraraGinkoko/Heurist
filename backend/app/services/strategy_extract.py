"""从一道题的解析中提取候选策略。"""
import logging

from app.models import Problem
from app.services.llm import chat_json
from app.services.prompt import STRATEGY_EXTRACT_PROMPT, build_strategy_user_prompt

logger = logging.getLogger("strategy")


def _analysis_text(problem: Problem) -> str:
    parts: list[str] = []
    if problem.analysis:
        parts.append(problem.analysis)
    for s in problem.solutions:
        if s.content and s.content.strip():
            parts.append(s.content)
    return "\n\n".join(parts)


async def extract_from_problem(problem: Problem) -> list[dict]:
    """分析题目解析，返回候选策略列表（含 scope 分类）。"""
    analysis = _analysis_text(problem)
    if not analysis.strip():
        return []

    messages = [
        {"role": "system", "content": STRATEGY_EXTRACT_PROMPT},
        {"role": "user", "content": build_strategy_user_prompt(problem.content, analysis)},
    ]
    data = await chat_json(messages)
    strategies = data.get("strategies", []) if isinstance(data, dict) else []
    logger.info("problem %s -> %d candidate strategies", problem.id, len(strategies))
    return strategies
