"""文档入库：markdown → 分块 → Document + DocumentChunk。"""
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document, DocumentChunk
from app.services.chunking import build_chunks

logger = logging.getLogger("documents")


async def import_markdown(
    db: AsyncSession,
    *,
    title: str,
    markdown: str,
    doc_type: str | None = None,
    source_name: str | None = None,
    file_path: str | None = None,
    page_count: int | None = None,
) -> tuple[Document, int]:
    doc = Document(
        title=title,
        doc_type=doc_type,
        source_name=source_name,
        file_path=file_path,
        page_count=page_count,
    )
    db.add(doc)
    await db.flush()

    raw = build_chunks(markdown)
    created: list[DocumentChunk] = []
    for c in raw:
        chunk = DocumentChunk(
            document_id=doc.id,
            heading=c["heading"],
            content=c["content"],
            primary_type=c["primary_type"],
            tags=c["tags"],
            order_index=c["order_index"],
        )
        db.add(chunk)
        created.append(chunk)
    await db.flush()

    # 回填父子关系
    for i, c in enumerate(raw):
        if c["parent_index"] is not None:
            created[i].parent_id = created[c["parent_index"]].id

    await db.commit()
    logger.info("document %s imported: %d chunks", doc.id, len(created))
    return doc, len(created)
