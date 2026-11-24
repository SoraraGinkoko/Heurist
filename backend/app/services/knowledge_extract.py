"""讲义 → 知识点内容条目（定义 / 定理 / 公式 / 常见形式）。"""
import logging
import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chapter, DocumentChunk, KnowledgeContent, KnowledgePoint
from app.services.llm import chat_json
from app.services.prompt import KNOWLEDGE_EXTRACT_PROMPT, build_knowledge_user_prompt

logger = logging.getLogger("knowledge")


def _match_chapter(chapters: list[Chapter], name: str | None) -> Chapter | None:
    if not chapters:
        return None
    if name:
        n = name.strip()
        for c in chapters:
            if n and (n in c.name or c.name in n):
                return c
        toks = [t for t in re.split(r"[、，与和\s]+", n) if len(t) >= 2]
        for c in chapters:
            if any(t in c.name for t in toks):
                return c
    return chapters[0]


async def extract_from_chunk(chunk: DocumentChunk, chapters: list[str]) -> list[dict]:
    messages = [
        {"role": "system", "content": KNOWLEDGE_EXTRACT_PROMPT},
        {
            "role": "user",
            "content": build_knowledge_user_prompt(chunk.heading, chunk.content, chapters),
        },
    ]
    data = await chat_json(messages, purpose="knowledge")
    items = data.get("contents", []) if isinstance(data, dict) else []
    logger.info("chunk %s -> %d knowledge contents", chunk.id, len(items))
    return items


async def apply_content_items(
    db: AsyncSession, chunk: DocumentChunk, items: list[dict]
) -> dict:
    """把已提取的内容条目写入知识点（供合并提取复用）。"""
    chapters = list((await db.scalars(select(Chapter).order_by(Chapter.sort_order))).all())
    existing_kps = list((await db.scalars(select(KnowledgePoint))).all())
    by_name = {k.name: k for k in existing_kps}

    created_kps: list[KnowledgePoint] = []
    added = 0
    skipped = 0

    for it in items:
        kp_name = (it.get("knowledge_point") or "").strip()
        content = (it.get("content") or "").strip()
        ctype = (it.get("content_type") or "note").strip()
        if not kp_name or not content:
            skipped += 1
            continue

        kp = by_name.get(kp_name)
        if kp is None:
            chap = _match_chapter(chapters, it.get("chapter"))
            if chap is None:
                skipped += 1
                continue
            kp = KnowledgePoint(chapter_id=chap.id, name=kp_name)
            db.add(kp)
            await db.flush()
            by_name[kp_name] = kp
            created_kps.append(kp)

        db.add(
            KnowledgeContent(
                knowledge_point_id=kp.id,
                content_type=ctype,
                content=content,
                chunk_id=chunk.id,
                review_status="pending_review",
            )
        )
        added += 1

    await db.commit()
    return {"contents": added, "new_kps": created_kps, "skipped": skipped}


async def apply_knowledge_contents(db: AsyncSession, chunk: DocumentChunk) -> dict:
    chapters = list((await db.scalars(select(Chapter).order_by(Chapter.sort_order))).all())
    items = await extract_from_chunk(chunk, [c.name for c in chapters])
    return await apply_content_items(db, chunk, items)
