"""用 AI 判定答案数学等价性，得到真实正确率。"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")

from app.services.llm import chat_json  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

JUDGE = r"""你是一名考研数学阅卷员。下面给出【标准答案】和两个 AI 的答案。

判断每个 AI 答案与标准答案是否**数学等价**（只是写法不同也算等价，例如 1/e 与 e^{-1}、√2 与 \sqrt{2}、36 与 (C) 36）。
标准答案为空或 none 时，一律返回 null。

只输出 JSON。
{"a_equivalent": true, "b_equivalent": true, "reason": "一句话"}"""


async def main() -> None:
    a = {r["id"]: r for r in json.loads((ROOT / "test" / "solve_results.json").read_text("utf-8"))}
    b = {r["id"]: r for r in json.loads((ROOT / "test" / "solve_direct_results.json").read_text("utf-8"))}

    rows = []
    for pid in sorted(a):
        ra, rb = a[pid], b.get(pid, {})
        std = ra.get("standard_answer")
        if not std or not str(std).strip():
            rows.append({"id": pid, "note": "无标准答案", "a_ok": None, "b_ok": None})
            continue
        if rb.get("error"):
            rows.append({"id": pid, "note": "B 出错", "a_ok": None, "b_ok": None})
            continue
        try:
            data = await chat_json(
                [
                    {"role": "system", "content": JUDGE},
                    {
                        "role": "user",
                        "content": (
                            f"【标准答案】{std}\n"
                            f"【AI-A 答案】{ra.get('ai_answer')}\n"
                            f"【AI-B 答案】{rb.get('ai_answer')}"
                        ),
                    },
                ],
                purpose="test",
            )
            ok_a = data.get("a_equivalent")
            ok_b = data.get("b_equivalent")
            rows.append({"id": pid, "a_ok": ok_a, "b_ok": ok_b, "reason": data.get("reason")})
            print(f"#{pid} A={ok_a} B={ok_b}", flush=True)
        except Exception as e:  # noqa: BLE001
            rows.append({"id": pid, "a_ok": None, "b_ok": None, "error": str(e)})
            print(f"#{pid} ERROR {e}", flush=True)

    (ROOT / "test" / "answer_equivalence.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    judged = [r for r in rows if r.get("a_ok") is not None]
    a_ok = sum(1 for r in judged if r["a_ok"])
    b_ok = sum(1 for r in judged if r["b_ok"])
    print(f"judged={len(judged)} A_correct={a_ok} B_correct={b_ok}")


if __name__ == "__main__":
    asyncio.run(main())
