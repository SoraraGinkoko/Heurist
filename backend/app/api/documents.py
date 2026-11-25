import asyncio
import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import SessionLocal, get_db
from app.models import (
    AnswerBook,
    AnswerBookItem,
    Chapter,
    Document,
    DocumentChunk,
    KnowledgePoint,
    Problem,
    QuestionType,
)
from app.services.documents import import_markdown

logger = logging.getLogger("documents")

router = APIRouter()

_DOC_TASKS: dict[str, dict] = {}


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

    def page_base(d: Document) -> str | None:
        if not d.file_path:
            return None
        return f"/static/documents/{Path(d.file_path).name}"

    comp_rows = await db.execute(
        select(DocumentChunk.document_id, DocumentChunk.primary_type, func.count())
        .group_by(DocumentChunk.document_id, DocumentChunk.primary_type)
    )
    comp: dict[int, dict[str, int]] = {}
    for did, ptype, cnt in comp_rows.all():
        comp.setdefault(did, {})[ptype or "other"] = cnt

    return [
        {
            "id": d.id,
            "title": d.title,
            "doc_type": d.doc_type,
            "source_name": d.source_name,
            "page_count": d.page_count,
            "page_base": page_base(d),
            "composition": comp.get(d.id, {}),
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
    chap_names = list((await db.scalars(select(Chapter.name))).all())
    problems = await analyze_markdown(md, kps, qts, batch_size=5, chapter_names=chap_names)
    return {"problems": problems, "count": len(problems)}


async def _run_extract_problems(document_id: int, task_id: str) -> None:
    task = _DOC_TASKS[task_id]
    try:
        from app.services.import_pipeline import analyze_markdown

        async with SessionLocal() as db:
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
                c for c in chunks if c.primary_type == "problem" or "problem" in (c.tags or [])
            ]
            if not problem_chunks:
                task["status"] = "done"
                task["progress"] = 100
                task["stage"] = "没有题目块"
                task["problems"] = []
                return
            md = "\n\n".join(c.content for c in problem_chunks if c.content.strip())
            kps = list((await db.scalars(select(KnowledgePoint.name))).all())
            qts = list((await db.scalars(select(QuestionType.name))).all())
            chap_names = list((await db.scalars(select(Chapter.name))).all())

        def cb(done: int, total: int, questions: int) -> None:
            task["progress"] = int(100 * done / max(1, total))
            task["stage"] = f"结构化 {done}/{total} 批（共 {questions} 题）"

        problems = await analyze_markdown(
            md, kps, qts, batch_size=5, progress_cb=cb, chapter_names=chap_names
        )
        task["problems"] = problems
        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = "完成"
    except Exception as e:  # noqa: BLE001
        logger.exception("文档题目结构化失败")
        task["status"] = "error"
        task["error"] = str(e)


@router.post("/{document_id}/extract-problems-async")
async def extract_problems_async(
    document_id: int, db: AsyncSession = Depends(get_db)
):
    if await db.get(Document, document_id) is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    task_id = uuid.uuid4().hex
    _DOC_TASKS[task_id] = {
        "status": "running",
        "progress": 0,
        "stage": "准备中…",
        "problems": None,
        "error": None,
    }
    asyncio.create_task(_run_extract_problems(document_id, task_id))
    return {"task_id": task_id}


@router.get("/extract-problems/progress/{task_id}")
async def extract_problems_progress(task_id: str):
    task = _DOC_TASKS.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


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
    doc_type: str | None = None,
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

            # MinerU 是同步 subprocess，必须放线程里，否则会堵死事件循环
            md = await asyncio.to_thread(extract_markdown, str(tmp_path))
        except Exception:  # noqa: BLE001
            from app.services.pdf_extract import extract_pdf

            pages = await asyncio.to_thread(extract_pdf, str(tmp_path))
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


def _render_pages(pdf_path: Path, out_dir: Path) -> int:
    """把 PDF 每页渲染成 PNG，返回页数。"""
    import pymupdf

    doc = pymupdf.open(str(pdf_path))
    for i in range(doc.page_count):
        pix = doc[i].get_pixmap(dpi=150)
        pix.save(str(out_dir / f"p{i + 1:03d}.png"))
    return doc.page_count


async def _run_pdf_import(
    task_id: str, tmp_path: Path, filename: str, doc_type: str | None = None
) -> None:
    task = _DOC_TASKS[task_id]
    try:
        task["progress"] = 10
        task["stage"] = "MinerU 解析中…"
        try:
            from app.services.mineru_extract import extract_markdown

            md = await asyncio.to_thread(extract_markdown, str(tmp_path))
        except Exception:  # noqa: BLE001
            logger.exception("MinerU 失败，回退文本提取")
            from app.services.pdf_extract import extract_pdf

            pages = await asyncio.to_thread(extract_pdf, str(tmp_path))
            md = "\n\n".join(str(p.get("markdown", "")) for p in pages)

        # 保留原 PDF 并渲染每页，供资料页对照
        doc_dir = Path("data") / "documents" / uuid.uuid4().hex
        doc_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = doc_dir / "original.pdf"
        page_count: int | None = None
        try:
            tmp_path.replace(pdf_path)
            page_count = await asyncio.to_thread(_render_pages, pdf_path, doc_dir)
        except Exception:  # noqa: BLE001
            logger.exception("渲染原页失败")

        task["progress"] = 75
        task["stage"] = "分块入库中…"
        async with SessionLocal() as db:
            doc, n = await import_markdown(
                db,
                title=filename,
                markdown=md,
                doc_type=doc_type,
                source_name=filename,
                file_path=str(doc_dir),
                page_count=page_count,
            )
        task["document_id"] = doc.id
        task["chunks"] = n
        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = "完成"
    except Exception as e:  # noqa: BLE001
        logger.exception("PDF 导入失败")
        task["status"] = "error"
        task["error"] = str(e)
    finally:
        tmp_path.unlink(missing_ok=True)


@router.post("/import-pdf-async")
async def import_pdf_async(
    file: UploadFile = File(...),
    doc_type: str | None = None,
):
    suffix = Path(file.filename or "doc.pdf").suffix or ".pdf"
    tmp_dir = Path("tmp-documents")
    tmp_dir.mkdir(exist_ok=True)
    tmp_path = tmp_dir / f"{uuid.uuid4().hex}{suffix}"
    tmp_path.write_bytes(await file.read())

    task_id = uuid.uuid4().hex
    _DOC_TASKS[task_id] = {
        "status": "running",
        "progress": 5,
        "stage": "上传完成…",
        "document_id": None,
        "chunks": None,
        "error": None,
    }
    asyncio.create_task(
        _run_pdf_import(task_id, tmp_path, file.filename or "未命名资料", doc_type)
    )
    return {"task_id": task_id}


@router.get("/import-pdf/progress/{task_id}")
async def import_pdf_progress(task_id: str):
    task = _DOC_TASKS.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


async def _run_extract_lecture(task_id: str, document_id: int) -> None:
    task = _DOC_TASKS[task_id]
    try:
        from app.models import Technique
        from app.services.lecture_extract import apply_combined

        async with SessionLocal() as db:
            chunks = list(
                (
                    await db.scalars(
                        select(DocumentChunk)
                        .where(DocumentChunk.document_id == document_id)
                        .order_by(DocumentChunk.order_index)
                    )
                ).all()
            )
            lecture_chunks = [
                c
                for c in chunks
                if any(
                    t in (c.tags or [])
                    for t in ("lecture_method", "definition", "theorem", "formula", "common_form")
                )
            ]
            total = len(lecture_chunks)
            task["total"] = total
            existing = list((await db.scalars(select(Technique).order_by(Technique.id))).all())
            s_created = s_merged = 0
            k_contents = k_new = 0

            for i, c in enumerate(lecture_chunks, 1):
                task["stage"] = f"提取 {i}/{total}（#{c.id}）"
                task["progress"] = int(100 * (i - 1) / max(1, total))
                r = await apply_combined(db, c, existing)
                s_created += len(r["created"])
                s_merged += len(r["merged"])
                k_contents += r["knowledge"]["contents"]
                k_new += len(r["knowledge"]["new_kps"])

        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = "完成"
        task["result"] = {
            "strategies_created": s_created,
            "strategies_merged": s_merged,
            "knowledge_contents": k_contents,
            "new_kps": k_new,
            "chunks": total,
        }
    except Exception as e:  # noqa: BLE001
        logger.exception("批量提取讲义失败")
        task["status"] = "error"
        task["error"] = str(e)


@router.post("/{document_id}/extract-lecture-async")
async def extract_lecture_async(
    document_id: int, db: AsyncSession = Depends(get_db)
):
    if await db.get(Document, document_id) is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    task_id = uuid.uuid4().hex
    _DOC_TASKS[task_id] = {
        "status": "running",
        "progress": 0,
        "stage": "准备中…",
        "total": 0,
        "result": None,
        "error": None,
    }
    asyncio.create_task(_run_extract_lecture(task_id, document_id))
    return {"task_id": task_id}


@router.get("/extract-lecture/progress/{task_id}")
async def extract_lecture_progress(task_id: str):
    task = _DOC_TASKS.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


async def _run_answer_book(task_id: str, document_id: int) -> None:
    task = _DOC_TASKS[task_id]
    try:
        from app.services import problems as problem_service
        from app.services.answer_resolve import resolve_answer
        from app.services.pdf_book import build_answer_book

        async with SessionLocal() as db:
            doc = await db.get(Document, document_id)
            if doc is None:
                raise ValueError("文档不存在")
            problem_ids = list(
                (
                    await db.scalars(
                        select(Problem.id)
                        .where(Problem.source_name == doc.source_name)
                        .order_by(Problem.id)
                    )
                ).all()
            )
            total = len(problem_ids)
            task["total"] = total
            entries: list[dict] = []
            for i, pid in enumerate(problem_ids, 1):
                task["stage"] = f"解析第 {i}/{total} 题"
                task["progress"] = int(100 * (i - 1) / max(1, total))
                p = await problem_service.get_problem(db, pid)
                if p is None:
                    continue
                r = await resolve_answer(db, p)
                label = {
                    "problem": "题库（原题答案）",
                    "bank": f"题库（同题 #{r.get('matched_id')}）",
                    "ai": "AI 策略解",
                }.get(r.get("source"), str(r.get("source")))
                entries.append(
                    {
                        "index": i,
                        "problem_id": p.id,
                        "content": p.content,
                        "answer": r.get("answer"),
                        "analysis": r.get("analysis"),
                        "source": r.get("source"),
                        "source_label": label,
                    }
                )

            # 存档到数据库
            book = AnswerBook(document_id=document_id, title=doc.title)
            db.add(book)
            await db.flush()
            for e in entries:
                db.add(
                    AnswerBookItem(
                        book_id=book.id,
                        seq=e["index"],
                        problem_id=e["problem_id"],
                        answer=e["answer"],
                        analysis=e["analysis"],
                        source=e["source"],
                    )
                )
            await db.commit()
            task["book_id"] = book.id

            data = build_answer_book(doc.title, entries)
            out = Path("data") / "answers" / f"doc_{document_id}.pdf"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
            task["pdf_url"] = f"/static/answers/doc_{document_id}.pdf"
            task["count"] = total

        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = "完成"
    except Exception as e:  # noqa: BLE001
        logger.exception("生成答案册失败")
        task["status"] = "error"
        task["error"] = str(e)


@router.post("/{document_id}/answer-book-async")
async def answer_book_async(document_id: int, db: AsyncSession = Depends(get_db)):
    if await db.get(Document, document_id) is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    task_id = uuid.uuid4().hex
    _DOC_TASKS[task_id] = {
        "status": "running",
        "progress": 0,
        "stage": "准备中…",
        "total": 0,
        "pdf_url": None,
        "count": 0,
        "error": None,
    }
    asyncio.create_task(_run_answer_book(task_id, document_id))
    return {"task_id": task_id}


@router.get("/answer-book/progress/{task_id}")
async def answer_book_progress(task_id: str):
    task = _DOC_TASKS.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task
