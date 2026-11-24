"""统一模型适配层（OpenAI 兼容协议）。

当前默认 DeepSeek；切换供应商只需改 .env 里的 LLM_BASE_URL / LLM_MODEL。
"""
import json
import logging

import httpx

from app.config import settings

logger = logging.getLogger("llm")


class LLMError(Exception):
    pass


async def chat_json(messages: list[dict]) -> dict:
    """调用模型并返回解析后的 JSON 对象。"""
    if not settings.llm_api_key:
        raise LLMError("未配置 LLM_API_KEY（请在 backend/.env 设置 LLM_API_KEY=...）")

    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature,
        "max_tokens": 8192,
        "response_format": {"type": "json_object"},
    }

    last_err: Exception | None = None
    for attempt in range(settings.llm_max_retries + 1):
        try:
            async with httpx.AsyncClient(timeout=settings.llm_timeout) as client:
                resp = await client.post(
                    url,
                    json=payload,
                    headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                logger.info("LLM ok model=%s attempt=%d chars=%d", settings.llm_model, attempt + 1, len(content))
                return _parse_json(content)
        except Exception as e:  # noqa: BLE001
            last_err = e
            logger.warning("LLM 调用失败 attempt=%d: %s", attempt + 1, e)

    raise LLMError(f"LLM 调用失败：{last_err}")


def _parse_json(content: str) -> dict:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start >= 0 and end > start:
            return json.loads(content[start : end + 1])
        raise
