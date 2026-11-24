"""讲义 → 策略 / 知识点：合并提取，由 AI 自己判断产出哪种（可能两者都有）。"""
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DocumentChunk, Technique, TechniqueEvidence
from app.services.llm import chat_json
from app.services.prompt import (
    LECTURE_COMBINED_PROMPT,
    LECTURE_STRATEGY_PROMPT,
    build_combined_user_prompt,
    build_lecture_user_prompt,
)

logger = logging.getLogger("lecture")

# 证据权重：讲义 > 例题（仅用于派生「证据强度」展示，不影响审核状态）
LECTURE_WEIGHT = 3.0


def _add_lecture_evidence(db: AsyncSession, technique_id: int, chunk_id: int) -> None:
    db.add(
        TechniqueEvidence(
            technique_id=technique_id,
            evidence_type="lecture",
            chunk_id=chunk_id,
            weight=LECTURE_WEIGHT,
            evidence_role="supporting",
            review_status="pending",
        )
    )


def _existing_brief(existing: list[Technique]) -> list[dict]:
    return [
        {
            "id": t.id,
            "name": t.name,
            "core_strategy": t.core_strategy,
            "applicability_conditions": t.applicability_conditions,
        }
        for t in existing
    ]


async def extract_from_chunk(chunk: DocumentChunk, existing: list[Technique]) -> list[dict]:
    """只提策略（供单块「提策略」按钮用）。"""
    messages = [
        {"role": "system", "content": LECTURE_STRATEGY_PROMPT},
        {
            "role": "user",
            "content": build_lecture_user_prompt(
                chunk.heading, chunk.content, _existing_brief(existing)
            ),
        },
    ]
    data = await chat_json(messages, purpose="lecture")
    strategies = data.get("strategies", []) if isinstance(data, dict) else []
    logger.info("chunk %s -> %d lecture strategies", chunk.id, len(strategies))
    return strategies


async def _apply_strategy_items(
    db: AsyncSession, chunk: DocumentChunk, existing: list[Technique], candidates: list[dict]
) -> tuple[list[Technique], list[dict], list[dict]]:
    created: list[Technique] = []
    merged: list[dict] = []
    skipped: list[dict] = []

    for c in candidates:
        name = (c.get("name") or "").strip()
        level = c.get("level") or "specific"
        if not name or level == "single_question":
            skipped.append({"name": c.get("name"), "level": level})
            continue

        merge_id = c.get("merge_into")
        target = (
            next((t for t in existing if t.id == merge_id), None)
            if isinstance(merge_id, int)
            else None
        )
        if target is not None:
            _add_lecture_evidence(db, target.id, chunk.id)
            merged.append({"id": target.id, "name": target.name, "reason": c.get("merge_reason")})
            continue

        technique = Technique(
            name=name,
            level=level,
            category="通用方法" if level == "general" else "特定技巧",
            core_strategy=c.get("core_strategy"),
            steps=c.get("steps"),
            recognition_features=c.get("recognition_features"),
            applicability_conditions=c.get("applicability_conditions"),
            pitfalls=c.get("pitfalls"),
            review_status="pending_review",
        )
        db.add(technique)
        await db.flush()
        _add_lecture_evidence(db, technique.id, chunk.id)
        created.append(technique)
        existing.append(technique)

    return created, merged, skipped


async def apply_lecture_strategies(
    db: AsyncSession, chunk: DocumentChunk, existing: list[Technique]
) -> dict:
    candidates = await extract_from_chunk(chunk, existing)
    created, merged, skipped = await _apply_strategy_items(db, chunk, existing, candidates)
    await db.commit()
    return {"created": created, "merged": merged, "skipped": skipped}


async def apply_combined(
    db: AsyncSession, chunk: DocumentChunk, existing: list[Technique]
) -> dict:
    """一次调用同时产出策略 + 知识点，由 AI 判断该归哪种。"""
    from sqlalchemy import select

    from app.models import Chapter
    from app.services.knowledge_extract import apply_content_items

    chapters = list((await db.scalars(select(Chapter).order_by(Chapter.sort_order))).all())
    messages = [
        {"role": "system", "content": LECTURE_COMBINED_PROMPT},
        {
            "role": "user",
            "content": build_combined_user_prompt(
                chunk.heading,
                chunk.content,
                _existing_brief(existing),
                [c.name for c in chapters],
            ),
        },
    ]
    data = await chat_json(messages, purpose="lecture")
    strategies = data.get("strategies", []) if isinstance(data, dict) else []
    contents = data.get("contents", []) if isinstance(data, dict) else []

    created, merged, skipped = await _apply_strategy_items(db, chunk, existing, strategies)
    knowledge = await apply_content_items(db, chunk, contents)
    await db.commit()
    logger.info(
        "chunk %s -> strategies %d/%d, contents %d",
        chunk.id,
        len(created),
        len(merged),
        knowledge["contents"],
    )
    return {"created": created, "merged": merged, "skipped": skipped, "knowledge": knowledge}
