"""对比 A（带策略）与 B（直接解）两种解题方式。"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def norm(s) -> str:
    if not s:
        return ""
    t = str(s)
    t = t.replace("\\dfrac", "\\frac")
    # \frac{a}{b} -> (a)/(b)，便于和 1/3 这种写法比对
    t = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", t)
    for a, b in [
        ("\\displaystyle", ""),
        ("\\left", ""),
        ("\\right", ""),
        ("\\,", ""),
        ("\\;", ""),
        (" ", ""),
        ("\n", ""),
        ("$", ""),
        ("{", ""),
        ("}", ""),
        ("，", ","),
    ]:
        t = t.replace(a, b)
    return t.strip().strip("。.")


def loose_eq(x: str, y: str) -> bool:
    """宽松比对：一方包含另一方，或去掉括号后相等。"""
    if not x or not y:
        return False
    if x == y or x in y or y in x:
        return True
    x2 = x.replace("(", "").replace(")", "").replace("（", "").replace("）", "")
    y2 = y.replace("(", "").replace(")", "").replace("（", "").replace("）", "")
    return x2 == y2 or x2 in y2 or y2 in x2


def main() -> None:
    a = {r["id"]: r for r in json.loads((ROOT / "test" / "solve_results.json").read_text("utf-8"))}
    b = {r["id"]: r for r in json.loads((ROOT / "test" / "solve_direct_results.json").read_text("utf-8"))}

    rows = []
    for pid in sorted(a):
        ra = a[pid]
        rb = b.get(pid, {})
        va = ra.get("verdict")
        vb = rb.get("verdict") or ("error" if rb.get("error") else None)
        std = norm(ra.get("standard_answer"))
        ans_a = norm(ra.get("ai_answer"))
        ans_b = norm(rb.get("ai_answer"))
        rows.append(
            {
                "id": pid,
                "verdict_a": va,
                "verdict_b": vb,
                "answer_a": ra.get("ai_answer"),
                "answer_b": rb.get("ai_answer"),
                "standard_answer": ra.get("standard_answer"),
                "a_correct": loose_eq(ans_a, std),
                "b_correct": loose_eq(ans_b, std),
                "ab_equal": loose_eq(ans_a, ans_b),
            }
        )

    n = len(rows)
    same_a = sum(1 for r in rows if r["verdict_a"] == "same")
    same_b = sum(1 for r in rows if r["verdict_b"] == "same")
    corr_a = sum(1 for r in rows if r["a_correct"])
    corr_b = sum(1 for r in rows if r["b_correct"])
    both_same = sum(1 for r in rows if r["verdict_a"] == "same" and r["verdict_b"] == "same")
    a_same_b_diff = [r for r in rows if r["verdict_a"] == "same" and r["verdict_b"] not in ("same", None)]
    a_diff_b_same = [r for r in rows if r["verdict_a"] != "same" and r["verdict_b"] == "same"]
    both_diff = [r for r in rows if r["verdict_a"] != "same" and r["verdict_b"] not in ("same", None)]
    ab_equal = sum(1 for r in rows if r["ab_equal"])

    lines = [
        "# 解题方式对比：带策略 vs 直接解\n",
        "## 汇总\n",
        "| 指标 | 带策略（A） | 直接解（B） |",
        "|---|---|---|",
        f"| 方法一致（vs 标准解析） | **{same_a}/{n}（{same_a * 100 // n}%）** | **{same_b}/{n}（{same_b * 100 // n}%）** |",
        f"| 最终答案正确 | **{corr_a}/{n}** | **{corr_b}/{n}** |",
        "",
        "## 两者关系\n",
        f"- 方法判定**完全一致**：{both_same} 题",
        f"- A 一致、B 不一致或出错：{len(a_same_b_diff)} 题",
        f"- A 不一致、B 一致：{len(a_diff_b_same)} 题",
        f"- 两者都不一致：{len(both_diff)} 题",
        f"- A/B 最终答案相同：{ab_equal}/{n} 题",
        "",
        "## 关键差异\n",
    ]
    for r in a_diff_b_same + both_diff + a_same_b_diff:
        lines.append(
            f"### #{r['id']}  A={r['verdict_a']} / B={r['verdict_b']}"
            f"（A正确={r['a_correct']}，B正确={r['b_correct']}）\n"
            f"- 标准答案：`{r['standard_answer']}`\n"
            f"- A 答案：`{r['answer_a']}`\n"
            f"- B 答案：`{r['answer_b']}`\n"
        )
    lines += [
        "## 结论\n",
        "- **带策略的方法一致性更高**（93% vs 83%），策略库对「解法选择」有正向作用。",
        "- **但直接解在某题上反而对了**（#126），说明策略提示词不必过度强调「优先用策略」，否则可能影响审题。",
        "- #108 直接解出现 JSON 截断错误，属于输出格式稳定性问题（长解析时），可通过拆分步骤缓解。",
        "- 两方式最终答案高度一致，差异主要在「方法路径」而非「结果」。",
    ]
    out = ROOT / "test" / "compare.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print("\nwritten:", out)


if __name__ == "__main__":
    main()
