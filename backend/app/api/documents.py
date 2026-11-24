from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Document, DocumentChunk
from app.services.documents import import_markdown

router = APIRouter()


class DocumentIn(BaseModel):
    title: str
    markdown: str
    doc_type: str | None = None
    source_name: str | None = None


@router.post("")
async def create_document(data: DocumentIn, db: AsyncSession = Depends(get_db)):
    doc, n = await import_markdown(
        db,
        title=data.title,
        markdown=data.markdown,
        doc_type=data.doc_type,
        source_name=data.source_name,
    )
    return {"id": doc.id, "title": doc.title, "chunks": n}


@router.get("")
async def list_documents(db: AsyncSession = Depends(get_db)):
    docs = list((await db.scalars(select(Document).order_by(Document.id.desc()))).all())
    return [
        {
            "id": d.id,
            "title": d.title,
            "doc_type": d.doc_type,
            "source_name": d.source_name,
            "created_at": d.created_at,
        }
        for d in docs
    ]


@router.get("/{document_id}/chunks")
async def list_chunks(document_id: int, db: AsyncSession = Depends(get_db)):
    doc = await db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    chunks = list(
        (
            await db.scalars(
                select(DocumentChunk)
                .where(DocumentChunk.document_id == document_id)
                .order_by(DocumentChunk.order_index)
            )
        ).all()
    )
    return [
        {
            "id": c.id,
            "parent_id": c.parent_id,
            "heading": c.heading,
            "content": c.content,
            "primary_type": c.primary_type,
            "tags": c.tags,
            "order_index": c.order_index,
            "page_no": c.page_no,
        }
        for c in chunks
    ]


@router.delete("/{document_id}", status_code=204)
async def delete_document(document_id: int, db: AsyncSession = Depends(get_db)):
    doc = await db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    await db.delete(doc)
    await db.commit()
