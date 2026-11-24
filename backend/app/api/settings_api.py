from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import LlmUsage
from app.services.app_settings import get_all, mask_key, set_values

router = APIRouter()


class LlmSettingsIn(BaseModel):
    base_url: str | None = None
    api_key: str | None = None  # 空串/None 表示不修改
    model: str | None = None
    temperature: float | None = None
    price_input_per_1m: float | None = None
    price_output_per_1m: float | None = None


def _out(s: dict) -> dict:
    return {
        "base_url": s["llm_base_url"],
        "api_key_masked": mask_key(s["llm_api_key"]),
        "has_key": bool(s["llm_api_key"]),
        "model": s["llm_model"],
        "temperature": float(s["llm_temperature"] or 0),
        "price_input_per_1m": float(s["price_input_per_1m"] or 0),
        "price_output_per_1m": float(s["price_output_per_1m"] or 0),
    }


@router.get("/llm")
async def get_llm_settings(db: AsyncSession = Depends(get_db)):
    return _out(await get_all(db))


@router.put("/llm")
async def update_llm_settings(data: LlmSettingsIn, db: AsyncSession = Depends(get_db)):
    values: dict[str, str] = {}
    if data.base_url is not None:
        values["llm_base_url"] = data.base_url.strip()
    if data.model is not None:
        values["llm_model"] = data.model.strip()
    if data.temperature is not None:
        values["llm_temperature"] = str(data.temperature)
    if data.price_input_per_1m is not None:
        values["price_input_per_1m"] = str(data.price_input_per_1m)
    if data.price_output_per_1m is not None:
        values["price_output_per_1m"] = str(data.price_output_per_1m)
    if data.api_key:
        values["llm_api_key"] = data.api_key.strip()
    return _out(await set_values(db, values))


@router.post("/llm/test")
async def test_llm(db: AsyncSession = Depends(get_db)):
    from app.services.llm import chat_json

    try:
        await chat_json(
            [
                {"role": "system", "content": '只输出 JSON：{"ok": true}'},
                {"role": "user", "content": "ping"},
            ],
            purpose="test",
        )
        return {"ok": True, "message": "连接成功"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "message": str(e)}


@router.get("/usage")
async def usage_stats(db: AsyncSession = Depends(get_db)):
    total = (
        await db.execute(
            select(
                func.coalesce(func.sum(LlmUsage.prompt_tokens), 0),
                func.coalesce(func.sum(LlmUsage.completion_tokens), 0),
                func.coalesce(func.sum(LlmUsage.total_tokens), 0),
                func.coalesce(func.sum(LlmUsage.cost), 0.0),
                func.count(LlmUsage.id),
            )
        )
    ).one()
    by_purpose = (
        await db.execute(
            select(
                LlmUsage.purpose,
                func.coalesce(func.sum(LlmUsage.prompt_tokens), 0),
                func.coalesce(func.sum(LlmUsage.completion_tokens), 0),
                func.coalesce(func.sum(LlmUsage.cost), 0.0),
                func.count(LlmUsage.id),
            ).group_by(LlmUsage.purpose)
        )
    ).all()
    by_day = (
        await db.execute(
            select(
                func.date(LlmUsage.created_at),
                func.coalesce(func.sum(LlmUsage.total_tokens), 0),
                func.coalesce(func.sum(LlmUsage.cost), 0.0),
            )
            .group_by(func.date(LlmUsage.created_at))
            .order_by(func.date(LlmUsage.created_at))
        )
    ).all()
    return {
        "total": {
            "prompt_tokens": total[0],
            "completion_tokens": total[1],
            "total_tokens": total[2],
            "cost": round(float(total[3]), 4),
            "calls": total[4],
        },
        "by_purpose": [
            {
                "purpose": r[0] or "unknown",
                "prompt_tokens": r[1],
                "completion_tokens": r[2],
                "cost": round(float(r[3]), 4),
                "calls": r[4],
            }
            for r in by_purpose
        ],
        "by_day": [
            {"date": str(r[0]), "total_tokens": r[1], "cost": round(float(r[2]), 4)} for r in by_day
        ],
    }


@router.delete("/usage")
async def clear_usage(db: AsyncSession = Depends(get_db)):
    await db.execute(delete(LlmUsage))
    await db.commit()
    return {"ok": True}


class AppSettingsIn(BaseModel):
    ai_review_auto: bool | None = None
    ai_review_threshold: float | None = None


@router.get("/app")
async def get_app_settings(db: AsyncSession = Depends(get_db)):
    s = await get_all(db)
    return {
        "ai_review_auto": s.get("ai_review_auto", "1") == "1",
        "ai_review_threshold": float(s.get("ai_review_threshold") or 0.7),
    }


@router.put("/app")
async def update_app_settings(data: AppSettingsIn, db: AsyncSession = Depends(get_db)):
    values: dict[str, str] = {}
    if data.ai_review_auto is not None:
        values["ai_review_auto"] = "1" if data.ai_review_auto else "0"
    if data.ai_review_threshold is not None:
        values["ai_review_threshold"] = str(data.ai_review_threshold)
    await set_values(db, values)
    return await get_app_settings(db)
