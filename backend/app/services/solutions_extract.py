"""解析册提取：从「只有解析、没有题干」的文本里抽出 (题号, 答案, 解析)。

解析册格式千变万化，所以不写死规则，交给 LLM 按题号结构化。
"""
import logging

from app.services.llm import chat_json

logger = logging.getLogger("solutions")

SOLUTIONS_PROMPT = """你是考研数学解析册结构化专家。

## 输入
某份试卷的**答案解析**文本（可能没有题干），格式五花八门，例如：
- 「1. 【答案】A 【解析】……」
- 「1. 由题意得……」
- 「（1）……」
- 可能带分组标题（「一、选择题 1-8」「二、填空题」）

## 任务
把每一题对应的**答案**和**解析**抽出来，按题号组织。

## 输出 JSON
{"solutions": [{"number": 1, "answer": "最终答案（如 A、2、x=1）或 null", "analysis": "解题过程/解析（保留 LaTeX）"}]}

## 规则
1. **题号**：识别 `1.`、`**1.**`、`（1）`、`第1题`、`1)` 等；分组标题（一、二、选择题、填空题）**不是**题号。
2. **answer**：选择题写选项（A/B/C/D）；填空/解答写最终结果；文中没有明确答案则填 null。
3. **analysis**：从「解析」「解」「分析」「证明」开始，到下一题之前；没有解析只有答案时，analysis 可为 null。
4. 保留 LaTeX（`$...$` 或 `$$...$$`）。
5. 按题号升序输出；同一题号只输出一条。
6. 不要编造内容；OCR 噪音可忽略。
"""


async def extract_solutions(text: str) -> list[dict]:
    """从解析册文本抽取 [{number, answer, analysis}]，按题号升序。"""
    if not text.strip():
        return []
    messages = [
        {"role": "system", "content": SOLUTIONS_PROMPT},
        {
            "role": "user",
            "content": f"解析册文本：\n\n{text[:14000]}\n\n请按 JSON 输出 solutions。",
        },
    ]
    data = await chat_json(messages, purpose="solutions")
    rows = data.get("solutions") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return []
    out: dict[int, dict] = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        try:
            n = int(r.get("number"))
        except (TypeError, ValueError):
            continue
        answer = (r.get("answer") or "").strip() or None
        analysis = (r.get("analysis") or "").strip() or None
        if answer is None and analysis is None:
            continue
        out[n] = {"number": n, "answer": answer, "analysis": analysis}
    return [out[k] for k in sorted(out)]
