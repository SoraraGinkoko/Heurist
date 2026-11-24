import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Document, DocumentChunk, KnowledgePoint, QuestionType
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


@router.post("/{document_id}/extract-problems")
async def extract_problems(document_id: int, db: AsyncSession = Depends(get_db)):
    """把文档里的 problem 块结构化进题库候选（不入库，返回给前端审核）。"""
    from app.services.import_pipeline import analyze_markdown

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
    problem_chunks = [
        c
        for c in chunks
        if c.primary_type == "problem" or "problem" in (c.tags or [])
    ]
    if not problem_chunks:
        return {"problems": [], "count": 0}

    md = "\n\n".join(c.content for c in problem_chunks if c.content.strip())
    kps = list((await db.scalars(select(KnowledgePoint.name))).all())
    qts = list((await db.scalars(select(QuestionType.name))).all())
    problems = await analyze_markdown(md, kps, qts, batch_size=5)
    return {"problems": problems, "count": len(problems)}


@router.delete("/{document_id}", status_code=204)
async def delete_document(document_id: int, db: AsyncSession = Depends(get_db)):
    doc = await db.get(Document, document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    await db.delete(doc)
    await db.commit()


@router.post("/import-pdf")
async def import_pdf(
    file: UploadFile = File(...),
    doc_type: str = "lecture",
    db: AsyncSession = Depends(get_db),
):
    """上传 PDF → MinerU 提取 markdown → 分块入库。"""
    suffix = Path(file.filename or "doc.pdf").suffix or ".pdf"
    tmp_dir = Path("tmp-documents")
    tmp_dir.mkdir(exist_ok=True)
    tmp_path = tmp_dir / f"{uuid.uuid4().hex}{suffix}"
    tmp_path.write_bytes(await file.read())

    try:
        try:
            from app.services.mineru_extract import extract_markdown

            md = extract_markdown(str(tmp_path))
        except Exception:  # noqa: BLE001
            from app.services.pdf_extract import extract_pdf

            pages = extract_pdf(str(tmp_path))
            md = "\n\n".join(str(p.get("markdown", "")) for p in pages)
    finally:
        tmp_path.unlink(missing_ok=True)

    doc, n = await import_markdown(
        db,
        title=file.filename or "未命名资料",
        markdown=md,
        doc_type=doc_type,
        source_name=file.filename,
    )
    return {"id": doc.id, "title": doc.title, "chunks": n}
