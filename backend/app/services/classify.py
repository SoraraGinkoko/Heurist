"""批量给题目补全科目/章节（AI 分类，分批）。"""
import logging

from app.services.llm import chat_json

logger = logging.getLogger("classify")

CLASSIFY_PROMPT = r"""你是一名考研数学教研员。下面给出若干道题目，以及【可选章节】。

请为每道题判断它属于哪个章节（必须从【可选章节】中选，且**完全一致**；都不像就留空）。

只输出 JSON。
{"items": [{"id": 1, "chapter": "章节名"}]}"""


async def classify_batch(problems: list, chapters: list[str]) -> list[dict]:
    lines = "\n".join(f'#{p.id}: {(p.content or "")[:120]}' for p in problems)
    chap = "、".join(chapters)
    messages = [
        {"role": "system", "content": CLASSIFY_PROMPT},
        {"role": "user", "content": f"【可选章节】{chap}\n\n【题目】\n{lines}"},
    ]
    data = await chat_json(messages, purpose="classify")
    items = data.get("items", []) if isinstance(data, dict) else []
    logger.info("classified %d problems", len(items))
    return items
