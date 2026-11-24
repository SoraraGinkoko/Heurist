"""解题对比测试（B）：不用策略库，直接让模型解题；再与标准解析对照。"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")

from sqlalchemy import select  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models import Problem  # noqa: E402
from app.services.llm import chat_json  # noqa: E402
from app.services.solve import normalize_exponent_scope  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
IDS = list(range(104, 134))

DIRECT_SOLVE_PROMPT = r"""你是一名考研数学解题助教。请解下面这道题。

## 要求
1. 先说明识别到的题目类型与关键特征（identified）。
2. 分步解答（steps），公式用 LaTeX；最终答案放 answer。
3. 自检（check）：说明如何验证答案（代入/边界/求导等），验证不了写"无法自检"。
4. 不编造；不确定的地方明确标出。
5. 只输出 JSON。

## 输出
{"identified": "...", "steps": "...", "answer": "...", "check": "...", "confidence": 0.0}"""

JUDGE_PROMPT = r"""你是一名考研数学教研员。下面给出一道题的【标准解析】和【AI 的解法】。

判断：两者**用的主要方法**是否一致？
- same：主要方法相同（步骤详略不同也算 same）
- partial：大方向相近，但关键手法/切入点不同
- different：方法完全不同

只输出 JSON。
{"verdict": "same|partial|different", "reason": "一句话说明"}"""


async def main() -> None:
    results = []
    async with SessionLocal() as db:
        problems = list(
            (await db.scalars(select(Problem).where(Problem.id.in_(IDS)).order_by(Problem.id))).all()
        )
        print(f"loaded {len(problems)}", flush=True)

        for i, p in enumerate(problems, 1):
            try:
                content = normalize_exponent_scope(p.content) or p.content
                data = await chat_json(
                    [
                        {"role": "system", "content": DIRECT_SOLVE_PROMPT},
                        {"role": "user", "content": content},
                    ],
                    purpose="test",
                )
                ai = data if isinstance(data, dict) else {}
                verdict = await chat_json(
                    [
                        {"role": "system", "content": JUDGE_PROMPT},
                        {
                            "role": "user",
                            "content": (
                                f"【标准解析】\n{p.analysis or '（无）'}\n\n"
                                f"【标准答案】\n{p.answer or '（无）'}\n\n"
                                f"【AI 的解法】\n识别：{ai.get('identified') or ''}\n"
                                f"步骤：{ai.get('steps') or ''}\n答案：{ai.get('answer') or ''}"
                            ),
                        },
                    ],
                    purpose="test",
                )
            except Exception as e:  # noqa: BLE001
                print(f"[{i}/{len(problems)}] #{p.id} ERROR {e}", flush=True)
                results.append({"id": p.id, "error": str(e)})
                continue
            results.append(
                {
                    "id": p.id,
                    "content": p.content,
                    "standard_answer": p.answer,
                    "standard_analysis": p.analysis,
                    "ai_identified": ai.get("identified"),
                    "ai_steps": ai.get("steps"),
                    "ai_answer": ai.get("answer"),
                    "ai_self_check": ai.get("check"),
                    "ai_confidence": ai.get("confidence"),
                    "verdict": verdict.get("verdict") if isinstance(verdict, dict) else None,
                    "verdict_reason": verdict.get("reason") if isinstance(verdict, dict) else None,
                }
            )
            print(f"[{i}/{len(problems)}] #{p.id} -> {results[-1]['verdict']}", flush=True)

    (ROOT / "test" / "solve_direct_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    same = sum(1 for r in results if r.get("verdict") == "same")
    partial = sum(1 for r in results if r.get("verdict") == "partial")
    diff = sum(1 for r in results if r.get("verdict") == "different")
    print(f"done: same={same} partial={partial} different={diff} total={len(results)}")


if __name__ == "__main__":
    asyncio.run(main())
