from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import DocumentChunk, KnowledgeContent, KnowledgePoint
from app.services.knowledge_extract import apply_knowledge_contents

router = APIRouter()


@router.post("/extract-from-chunk/{chunk_id}")
async def extract_from_chunk_endpoint(chunk_id: int, db: AsyncSession = Depends(get_db)):
    chunk = await db.get(DocumentChunk, chunk_id)
    if chunk is None:
        raise HTTPException(status_code=404, detail="块不存在")
    result = await apply_knowledge_contents(db, chunk)
    return {
        "contents": result["contents"],
        "new_kps": [{"id": k.id, "name": k.name} for k in result["new_kps"]],
        "skipped": result["skipped"],
    }


@router.get("/{kp_id}/contents")
async def list_contents(kp_id: int, db: AsyncSession = Depends(get_db)):
    kp = await db.get(KnowledgePoint, kp_id)
    if kp is None:
        raise HTTPException(status_code=404, detail="知识点不存在")
    rows = list(
        (
            await db.scalars(
                select(KnowledgeContent)
                .where(KnowledgeContent.knowledge_point_id == kp_id)
                .order_by(KnowledgeContent.id)
            )
        ).all()
    )
    return [
        {
            "id": c.id,
            "content_type": c.content_type,
            "content": c.content,
            "review_status": c.review_status,
            "chunk_id": c.chunk_id,
        }
        for c in rows
    ]


@router.get("/tree")
async def knowledge_tree(db: AsyncSession = Depends(get_db)):
    from app.models import Chapter, Subject

    subjects = list((await db.scalars(select(Subject).order_by(Subject.sort_order))).all())
    chapters = list((await db.scalars(select(Chapter).order_by(Chapter.sort_order))).all())
    kps = list((await db.scalars(select(KnowledgePoint).order_by(KnowledgePoint.sort_order))).all())
    counts: dict[int, int] = {}
    for c in await db.scalars(select(KnowledgeContent)):
        counts[c.knowledge_point_id] = counts.get(c.knowledge_point_id, 0) + 1
    by_chapter: dict[int, list] = {}
    for k in kps:
        by_chapter.setdefault(k.chapter_id, []).append(k)
    result = []
    for s in subjects:
        chs = []
        for c in chapters:
            if c.subject_id != s.id:
                continue
            chs.append(
                {
                    "id": c.id,
                    "name": c.name,
                    "knowledge_points": [
                        {"id": k.id, "name": k.name, "contents": counts.get(k.id, 0)}
                        for k in by_chapter.get(c.id, [])
                    ],
                }
            )
        result.append({"id": s.id, "name": s.name, "chapters": chs})
    return result
