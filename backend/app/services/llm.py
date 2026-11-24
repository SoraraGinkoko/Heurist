"""统一模型适配层（OpenAI 兼容协议）。

配置优先读取「设置」页保存的 DB 配置，未设置则回退 backend/.env。
每次调用记录 token 用量与花费。
"""
import json
import logging

import httpx

from app.config import settings

logger = logging.getLogger("llm")


class LLMError(Exception):
    pass


def _fallback_config() -> dict:
    return {
        "base_url": settings.llm_base_url,
        "api_key": settings.llm_api_key,
        "model": settings.llm_model,
        "temperature": settings.llm_temperature,
        "price_input_per_1m": 2.0,
        "price_output_per_1m": 8.0,
    }


async def _get_config() -> dict:
    from app.db import SessionLocal
    from app.services.app_settings import get_llm_config

    try:
        async with SessionLocal() as db:
            return await get_llm_config(db)
    except Exception:  # noqa: BLE001
        logger.exception("读取 LLM 配置失败，回退 .env")
        return _fallback_config()


async def _record_usage(cfg: dict, purpose: str, usage: dict | None) -> None:
    if not usage:
        return
    try:
        from app.db import SessionLocal
        from app.models import LlmUsage

        prompt_tokens = int(usage.get("prompt_tokens") or 0)
        completion_tokens = int(usage.get("completion_tokens") or 0)
        total_tokens = int(usage.get("total_tokens") or (prompt_tokens + completion_tokens))
        cost = (
            prompt_tokens / 1_000_000 * cfg["price_input_per_1m"]
            + completion_tokens / 1_000_000 * cfg["price_output_per_1m"]
        )
        async with SessionLocal() as db:
            db.add(
                LlmUsage(
                    model=cfg["model"],
                    purpose=purpose,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    cost=cost,
                )
            )
            await db.commit()
    except Exception:  # noqa: BLE001
        logger.exception("记录 token 用量失败")


async def chat_json(messages: list[dict], purpose: str = "llm") -> dict:
    """调用模型并返回解析后的 JSON 对象。"""
    cfg = await _get_config()
    if not cfg["api_key"]:
        raise LLMError("未配置 API Key（请在「设置」页填写，或在 backend/.env 设置 LLM_API_KEY）")

    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    payload = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": cfg["temperature"],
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
                    headers={"Authorization": f"Bearer {cfg['api_key']}"},
                )
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                await _record_usage(cfg, purpose, data.get("usage"))
                logger.info(
                    "LLM ok model=%s attempt=%d chars=%d", cfg["model"], attempt + 1, len(content)
                )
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
