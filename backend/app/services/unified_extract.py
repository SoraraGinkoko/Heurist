"""统一抽取：物理分窗 + LLM 一次产出题目与讲义。"""
import logging
import re

from app.services.llm import chat_json
from app.services.prompt import UNIFIED_EXTRACT_PROMPT, build_unified_user_prompt

logger = logging.getLogger("unified")


def split_windows(text: str, max_chars: int = 2800, overlap_paras: int = 1) -> list[str]:
    """按空行聚合成不超过 max_chars 的窗口，带少量重叠避免题目被拦腰截断。"""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    windows: list[str] = []
    buf: list[str] = []
    size = 0
    for p in paras:
        if buf and size + len(p) > max_chars:
            windows.append("\n\n".join(buf))
            keep = buf[-overlap_paras:] if overlap_paras > 0 else []
            buf = keep
            size = sum(len(x) for x in buf)
        buf.append(p)
        size += len(p)
    if buf:
        windows.append("\n\n".join(buf))
    return windows or ([text] if text.strip() else [])


async def extract_window(
    text: str, kp_names: list[str], qt_names: list[str], chapter_names: list[str]
) -> dict:
    """一次调用：产出 problems + lecture。"""
    messages = [
        {"role": "system", "content": UNIFIED_EXTRACT_PROMPT},
        {
            "role": "user",
            "content": build_unified_user_prompt(text, kp_names, qt_names, chapter_names),
        },
    ]
    data = await chat_json(messages, purpose="unified")
    return data if isinstance(data, dict) else {}
