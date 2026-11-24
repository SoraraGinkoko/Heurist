"""验证 #126 在加入「先复述表达式」后的表现。"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")

from app.db import SessionLocal  # noqa: E402
from app.services.llm import chat_json  # noqa: E402
from app.services.problems import get_problem  # noqa: E402
from app.services.prompt import SOLVE_PROMPT, build_solve_user_prompt  # noqa: E402
from app.services.solve import _brief, retrieve_strategies  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
IDS = [116, 126, 130]


async def main() -> None:
    out = []
    async with SessionLocal() as db:
        for pid in IDS:
            p = await get_problem(db, pid)
            if p is None:
                continue
            briefs = [_brief(t) for t in await retrieve_strategies(db, p)]
            data = await chat_json(
                [
                    {"role": "system", "content": SOLVE_PROMPT},
                    {"role": "user", "content": build_solve_user_prompt(p.content, briefs)},
                ],
                purpose="test",
            )
            data = data if isinstance(data, dict) else {}
            out.append(
                {
                    "id": pid,
                    "standard": p.answer,
                    "parsed": data.get("parsed"),
                    "answer": data.get("answer"),
                    "check": data.get("check"),
                    "steps": (data.get("steps") or "")[:300],
                }
            )
            print(f"#{pid} parsed={data.get('parsed')!r}", flush=True)
            print(f"    answer={data.get('answer')!r} standard={p.answer!r}", flush=True)
    (ROOT / "test" / "verify_126.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    asyncio.run(main())
