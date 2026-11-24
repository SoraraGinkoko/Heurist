"""讲义 → 策略：从 lecture_method 块提取策略，判断抽象层级，归并到已有策略，写证据。"""
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import DocumentChunk, Technique, TechniqueEvidence
from app.services.llm import chat_json
from app.services.prompt import LECTURE_STRATEGY_PROMPT, build_lecture_user_prompt

logger = logging.getLogger("lecture")

# 证据权重：讲义 > 例题（仅用于派生「证据强度」展示，不影响审核状态）
LECTURE_WEIGHT = 3.0


async def extract_from_chunk(chunk: DocumentChunk, existing: list[Technique]) -> list[dict]:
    messages = [
        {"role": "system", "content": LECTURE_STRATEGY_PROMPT},
        {
            "role": "user",
            "content": build_lecture_user_prompt(
                chunk.heading,
                chunk.content,
                [
                    {
                        "id": t.id,
                        "name": t.name,
                        "core_strategy": t.core_strategy,
                        "applicability_conditions": t.applicability_conditions,
                    }
                    for t in existing
                ],
            ),
        },
    ]
    data = await chat_json(messages, purpose="lecture")
    strategies = data.get("strategies", []) if isinstance(data, dict) else []
    logger.info("chunk %s -> %d lecture strategies", chunk.id, len(strategies))
    return strategies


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


async def apply_lecture_strategies(
    db: AsyncSession, chunk: DocumentChunk, existing: list[Technique]
) -> dict:
    candidates = await extract_from_chunk(chunk, existing)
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
        target = None
        if isinstance(merge_id, int):
            target = next((t for t in existing if t.id == merge_id), None)

        if target is not None:
            _add_lecture_evidence(db, target.id, chunk.id)
            merged.append(
                {"id": target.id, "name": target.name, "reason": c.get("merge_reason")}
            )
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

    await db.commit()
    return {"created": created, "merged": merged, "skipped": skipped}
