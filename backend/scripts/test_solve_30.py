"""解题系统测试：30 道题库里带答案的题，对比 AI 解法与标准解析的方法是否一致。

只读数据库、不写库；结果写到 test/ 目录。
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import Problem  # noqa: E402
from app.services.llm import chat_json  # noqa: E402
from app.services.prompt import SOLVE_PROMPT, build_solve_user_prompt  # noqa: E402
from app.services.solve import (  # noqa: E402
    _brief,
    normalize_exponent_scope,
    parse_expression,
    retrieve_strategies,
)

ROOT = Path(__file__).resolve().parents[2]
IDS = list(range(104, 134))  # 30 道

JUDGE_PROMPT = r"""你是一名考研数学教研员。下面给出一道题的【标准解析】和【AI 的解法】。

判断：两者**用的主要方法**是否一致？
- same：主要方法相同（步骤详略不同也算 same）
- partial：大方向相近，但关键手法/切入点不同
- different：方法完全不同

只输出 JSON。
{"verdict": "same|partial|different", "reason": "一句话说明"}"""


async def solve_one(db, problem: Problem) -> dict:
    strategies = await retrieve_strategies(db, problem)
    briefs = [_brief(t) for t in strategies]
    parsed = await parse_expression(problem.content)
    # 确定性优先：用正规化后的原文
    parsed_text = normalize_exponent_scope(problem.content)
    if not parsed_text.strip():
        parsed_text = problem.content
    messages = [
        {"role": "system", "content": SOLVE_PROMPT},
        {"role": "user", "content": build_solve_user_prompt(parsed_text, briefs)},
    ]
    data = await chat_json(messages, purpose="test")
    data = data if isinstance(data, dict) else {}
    data["parsed"] = parsed.get("parsed")
    return data


async def judge_one(problem: Problem, ai: dict) -> dict:
    messages = [
        {"role": "system", "content": JUDGE_PROMPT},
        {
            "role": "user",
            "content": (
                f"【标准解析】\n{problem.analysis or '（无）'}\n\n"
                f"【标准答案】\n{problem.answer or '（无）'}\n\n"
                f"【AI 的解法】\n识别：{ai.get('identified') or ''}\n"
                f"步骤：{ai.get('steps') or ''}\n答案：{ai.get('answer') or ''}"
            ),
        },
    ]
    data = await chat_json(messages, purpose="test")
    return data if isinstance(data, dict) else {}


async def main() -> None:
    results = []
    async with SessionLocal() as db:
        problems = list(
            (await db.scalars(select(Problem).where(Problem.id.in_(IDS)).order_by(Problem.id))).all()
        )
        print(f"loaded {len(problems)} problems", flush=True)

        for i, p in enumerate(problems, 1):
            full = await db.get(Problem, p.id)
            # 重新取带关系的对象
            from app.services.problems import get_problem

            full = await get_problem(db, p.id)
            if full is None:
                continue
            try:
                ai = await solve_one(db, full)
                verdict = await judge_one(full, ai)
            except Exception as e:  # noqa: BLE001
                print(f"[{i}/{len(problems)}] #{p.id} ERROR {e}", flush=True)
                results.append({"id": p.id, "error": str(e)})
                continue
            results.append(
                {
                    "id": p.id,
                    "content": full.content,
                    "standard_answer": full.answer,
                    "standard_analysis": full.analysis,
                    "ai_identified": ai.get("identified"),
                    "ai_parsed": ai.get("parsed"),
                    "ai_used_techniques": ai.get("used_techniques"),
                    "ai_no_strategy": ai.get("no_strategy"),
                    "ai_steps": ai.get("steps"),
                    "ai_answer": ai.get("answer"),
                    "ai_self_check": ai.get("check"),
                    "ai_confidence": ai.get("confidence"),
                    "verdict": verdict.get("verdict"),
                    "verdict_reason": verdict.get("reason"),
                }
            )
            print(f"[{i}/{len(problems)}] #{p.id} -> {verdict.get('verdict')}", flush=True)

    (ROOT / "test" / "solve_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    same = sum(1 for r in results if r.get("verdict") == "same")
    partial = sum(1 for r in results if r.get("verdict") == "partial")
    diff = sum(1 for r in results if r.get("verdict") == "different")
    print(f"done: same={same} partial={partial} different={diff} total={len(results)}")


if __name__ == "__main__":
    asyncio.run(main())
