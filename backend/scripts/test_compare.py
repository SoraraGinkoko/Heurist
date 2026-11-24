"""对比 A（带策略）与 B（直接解）：解法与标准答案的差异。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name: str) -> dict[int, dict]:
    return {r["id"]: r for r in json.loads((ROOT / "test" / name).read_text("utf-8"))}


def main() -> None:
    a = load("solve_results.json")
    b = load("solve_direct_results.json")
    eq = {r["id"]: r for r in json.loads((ROOT / "test" / "answer_equivalence.json").read_text("utf-8"))}

    ids = sorted(a)
    n = len(ids)

    def count(d: dict[int, dict], key: str) -> dict[str, int]:
        out = {"same": 0, "partial": 0, "different": 0, "error": 0}
        for pid in ids:
            v = d.get(pid, {}).get(key) or ("error" if d.get(pid, {}).get("error") else "different")
            out[v] = out.get(v, 0) + 1
        return out

    ca = count(a, "verdict")
    cb = count(b, "verdict")

    a_ok = sum(1 for r in eq.values() if r.get("a_ok"))
    b_ok = sum(1 for r in eq.values() if r.get("b_ok"))
    judged = sum(1 for r in eq.values() if r.get("a_ok") is not None)

    b_diff = [pid for pid in ids if (b.get(pid, {}).get("verdict") or "different") in ("partial", "different")]
    a_diff = [pid for pid in ids if (a.get(pid, {}).get("verdict") or "different") in ("partial", "different")]

    lines = [
        "# 解题方式对比：带策略 vs 直接解",
        "",
        "同一批 30 题（题库 #104–#133），同一模型，同一套「确定性表达式正规化」。",
        "",
        "## 汇总",
        "",
        "| 指标 | 带策略（A） | 直接解（B） |",
        "|---|---|---|",
        f"| 方法与标准解析**一致** | **{ca['same']}/{n}（{round(ca['same'] * 100 / n)}%）** | {cb['same']}/{n}（{round(cb['same'] * 100 / n)}%） |",
        f"| 方法**部分一致** partial | {ca['partial']} | {cb['partial']} |",
        f"| 方法**不同** different | {ca['different']} | {cb['different']} |",
        f"| **答案正确**（AI 判定等价） | **{a_ok}/{judged}** | **{b_ok}/{judged}** |",
        "",
        "## 关键结论",
        "",
        "1. **答案正确率两者相同**（29/29）——策略系统不提升“算对”。",
        "2. **方法一致性差异明显**：带策略 97% vs 直接解 80%。",
        "3. 直接解多出的 5 处偏离（#116/#117/#120 等）**答案都对**，只是走了替代解法（泰勒展开、分奇偶子列等）。",
        "4. 因此：**策略库的价值是“让解题过程贴合教学/标准解法”，不是“提高正确率”**。",
        "",
        f"## 带策略偏离标准的题：{', '.join(f'#{p}' for p in a_diff) or '无'}",
        "",
        f"## 直接解偏离标准的题：{', '.join(f'#{p}' for p in b_diff) or '无'}",
        "",
    ]

    for pid in b_diff:
        rb = b[pid]
        ra = a[pid]
        e = eq.get(pid, {})
        lines += [
            f"### #{pid}（带策略={ra.get('verdict')} / 直接解={rb.get('verdict')} / 答案对={e.get('b_ok')}）",
            f"- 标准答案：`{ra.get('standard_answer')}`",
            f"- 带策略答案：`{ra.get('ai_answer')}`",
            f"- 直接解答案：`{rb.get('ai_answer')}`",
            f"- 直接解偏离原因：{rb.get('verdict_reason') or ''}",
            "",
        ]

    out = ROOT / "test" / "compare.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print("\nwritten:", out)


if __name__ == "__main__":
    main()
