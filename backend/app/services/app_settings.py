"""运行时可编辑的 LLM 配置：存 app_settings 表，未设置的键回退到 backend/.env。"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import AppSetting

DEFAULTS: dict[str, str] = {
    "llm_base_url": settings.llm_base_url,
    "llm_api_key": settings.llm_api_key,
    "llm_model": settings.llm_model,
    "llm_temperature": str(settings.llm_temperature),
    "price_input_per_1m": "2.0",
    "price_output_per_1m": "8.0",
    "ai_review_auto": "1",
    "ai_review_threshold": "0.7",
}


async def get_all(db: AsyncSession) -> dict[str, str]:
    rows = (await db.scalars(select(AppSetting))).all()
    merged = dict(DEFAULTS)
    for r in rows:
        if r.value is not None:
            merged[r.key] = r.value
    return merged


async def get_llm_config(db: AsyncSession) -> dict:
    s = await get_all(db)
    return {
        "base_url": s["llm_base_url"],
        "api_key": s["llm_api_key"],
        "model": s["llm_model"],
        "temperature": float(s["llm_temperature"] or 0),
        "price_input_per_1m": float(s["price_input_per_1m"] or 0),
        "price_output_per_1m": float(s["price_output_per_1m"] or 0),
    }


async def set_values(db: AsyncSession, values: dict[str, str]) -> dict[str, str]:
    for k, v in values.items():
        if k not in DEFAULTS:
            continue
        row = await db.get(AppSetting, k)
        if row is None:
            db.add(AppSetting(key=k, value=v))
        else:
            row.value = v
    await db.commit()
    return await get_all(db)


def mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return key[:4] + "*" * (len(key) - 8) + key[-4:]
