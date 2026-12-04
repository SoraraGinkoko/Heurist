import asyncio
import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, select, update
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


# 智能抽取的物理窗口大小（字符）。5000 约为 2800 的 1.8 倍，调用数约减半。
_WINDOW_CHARS = 5000

async def _run_extract_problems(document_id: int, task_id: str) -> None:
    task = _DOC_TASKS[task_id]
    try:
        from app.services.dedup import hamming, normalize, simhash
        from app.services.unified_extract import extract_window, split_windows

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
            # 全文：优先子块段落（父 section 可能被截断），无子块则用父块
            sections = [c for c in chunks if c.parent_id is None]
            full_parts: list[str] = []
            for s in sections:
                kids = [c for c in chunks if c.parent_id == s.id]
                if kids:
                    full_parts.extend(k.content for k in kids if k.content and k.content.strip())
                elif s.content and s.content.strip():
                    full_parts.append(s.content)
            full_text = "\n\n".join(full_parts)

            kps = list((await db.scalars(select(KnowledgePoint.name))).all())
            qts = list((await db.scalars(select(QuestionType.name))).all())
            chap_names = list((await db.scalars(select(Chapter.name))).all())

        windows = split_windows(full_text, max_chars=_WINDOW_CHARS)
        total = len(windows)
        task["total"] = total

        problems: list[dict] = []
        lecture: list[dict] = []
        seen: set[str] = set()

        for i, win in enumerate(windows, 1):
            task["stage"] = f"智能抽取 {i}/{total}"
            task["progress"] = int(100 * (i - 1) / max(1, total))
            data = await extract_window(win, kps, qts, chap_names)
            for p in data.get("problems", []):
                key = normalize(str(p.get("content", "")))[:200]
                if key and key in seen:
                    continue
                seen.add(key)
                problems.append(p)
            lecture.extend(data.get("lecture", []))

        # 识别时直接查重题库：有同题就关联现有题目（linked_problem_id），无需重新入库
        linked = 0
        async with SessionLocal() as db:
            from app.services.answer_resolve import find_bank_match_by_content

            doc = await db.get(Document, document_id)
            for p in problems:
                match = await find_bank_match_by_content(db, str(p.get("content", "")))
                if match is not None:
                    p["linked_problem_id"] = match.id
                    linked += 1
            if doc is not None:
                doc.problems_json = problems
                await db.commit()

        task["problems"] = problems
        task["lecture"] = lecture
        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = f"完成（{len(problems)} 题，{linked} 题命中题库，{len(lecture)} 条讲义）"
    except Exception as e:  # noqa: BLE001
        logger.exception("文档智能抽取失败")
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
            md = "\n\n".join(getattr(p, "text", "") or "" for p in pages)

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
        # 重试：SQLite 偶发被其它写操作占住（unable to open database file / database is locked）
        from sqlalchemy.exc import OperationalError

        doc = None
        n = 0
        for attempt in range(3):
            try:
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
                break
            except OperationalError as e:
                logger.warning("分块入库失败（第 %d 次）: %s", attempt + 1, e)
                if attempt == 2:
                    raise
                await asyncio.sleep(1.5)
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


async def _run_solutions_import(task_id: str, tmp_path: Path) -> None:
    task = _DOC_TASKS[task_id]
    try:
        task["progress"] = 10
        task["stage"] = "解析 PDF…"
        try:
            from app.services.mineru_extract import extract_markdown

            md = await asyncio.to_thread(extract_markdown, str(tmp_path))
        except Exception:  # noqa: BLE001
            logger.exception("MinerU 失败，回退文本提取")
            from app.services.pdf_extract import extract_pdf

            pages = await asyncio.to_thread(extract_pdf, str(tmp_path))
            md = "\n\n".join(getattr(p, "text", "") or "" for p in pages)
        task["progress"] = 55
        task["stage"] = "提取答案与解析…"
        from app.services.solutions_extract import extract_solutions

        rows = await extract_solutions(md)
        task["solutions"] = rows
        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = f"完成（{len(rows)} 题）"
    except Exception as e:  # noqa: BLE001
        logger.exception("解析册导入失败")
        task["status"] = "error"
        task["error"] = str(e)
    finally:
        tmp_path.unlink(missing_ok=True)


@router.post("/solutions-import-async")
async def solutions_import_async(file: UploadFile = File(...)):
    suffix = Path(file.filename or "solutions.pdf").suffix or ".pdf"
    tmp_dir = Path("tmp-documents")
    tmp_dir.mkdir(exist_ok=True)
    tmp_path = tmp_dir / f"{uuid.uuid4().hex}{suffix}"
    tmp_path.write_bytes(await file.read())

    task_id = uuid.uuid4().hex
    _DOC_TASKS[task_id] = {
        "status": "running",
        "progress": 5,
        "stage": "上传完成…",
        "solutions": None,
        "error": None,
    }
    asyncio.create_task(_run_solutions_import(task_id, tmp_path))
    return {"task_id": task_id}


@router.get("/solutions-import/progress/{task_id}")
async def solutions_import_progress(task_id: str):
    task = _DOC_TASKS.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


async def _run_extract_lecture(task_id: str, document_id: int) -> None:
    task = _DOC_TASKS[task_id]
    try:
        from app.models import Technique
        from app.services.lecture_extract import apply_combined_batch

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
            _LECTURE_TYPES = ("lecture_method", "definition", "theorem", "formula", "common_form")
            lecture_chunks = [
                c
                for c in chunks
                if c.primary_type in _LECTURE_TYPES
                or any(t in (c.tags or []) for t in _LECTURE_TYPES)
            ]
            total = len(lecture_chunks)
            task["total"] = total
            existing = list((await db.scalars(select(Technique).order_by(Technique.id))).all())
            s_created = s_merged = 0
            k_contents = k_new = 0

            # 每批 8 段合并成一次调用（原来每段一次，调用数 ÷8）
            BATCH = 8
            for start in range(0, total, BATCH):
                batch = lecture_chunks[start : start + BATCH]
                end = min(start + BATCH, total)
                task["stage"] = f"提取 {start + 1}-{end}/{total}"
                task["progress"] = int(100 * start / max(1, total))
                r = await apply_combined_batch(db, batch, existing)
                s_created += r["created"]
                s_merged += r["merged"]
                k_contents += r["contents"]
                k_new += r["new_kps"]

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
        from app.services.answer_resolve import find_bank_match_by_content
        from app.services.pdf_book import build_answer_book
        from app.services.solve import solve_problem

        async with SessionLocal() as db:
            doc = await db.get(Document, document_id)
            if doc is None:
                raise ValueError("文档不存在")

            # 直接读「提取结果」生成答案册，无需先入库；每题查重题库，命中就用题库答案
            problems = list(doc.problems_json or [])
            if not problems:
                pids = list(
                    (
                        await db.scalars(
                            select(Problem.id)
                            .where(Problem.source_name == doc.source_name)
                            .order_by(Problem.id)
                        )
                    ).all()
                )
                for pid in pids:
                    p0 = await problem_service.get_problem(db, pid)
                    if p0 is not None:
                        problems.append(
                            {
                                "content": p0.content,
                                "answer": p0.answer,
                                "analysis": p0.analysis,
                                "linked_problem_id": p0.id,
                            }
                        )

            if not problems:
                raise ValueError(
                    "该文档还没有题目：请先『提取题目』并确认入库，再生成答案册"
                )

            total = len(problems)
            task["total"] = total
            entries: list[dict] = []
            for i, p in enumerate(problems, 1):
                task["stage"] = f"解析第 {i}/{total} 题"
                task["progress"] = int(100 * (i - 1) / max(1, total))
                content = p.get("content") or ""
                answer = p.get("answer")
                analysis = p.get("analysis")
                linked_id = p.get("linked_problem_id")
                matched_id = None
                source = "ai"

                if answer and str(answer).strip():
                    source = "problem"
                else:
                    bp = None
                    if linked_id:
                        bp = await db.get(Problem, linked_id)
                    if bp is None or not (bp.answer and bp.answer.strip()):
                        bp = await find_bank_match_by_content(db, content)
                    if bp is not None and bp.answer and bp.answer.strip():
                        answer, analysis, source, matched_id = bp.answer, bp.analysis, "bank", bp.id
                    else:
                        # 新题：AI 解出后自动入库，使其有 id、可勾错题
                        newp = Problem(
                            content=content,
                            answer=answer,
                            analysis=analysis,
                            source_name=doc.source_name,
                            review_status="pending",
                            solution_source="ai",
                        )
                        db.add(newp)
                        await db.flush()
                        new_id = newp.id
                        solved = await solve_problem(db, newp)
                        answer = solved.get("answer") or answer
                        analysis = solved.get("steps") or analysis
                        source = "ai"
                        matched_id = new_id
                        # 用 SQL 写回解出的答案，避免 commit 后读已过期对象
                        await db.execute(
                            update(Problem)
                            .where(Problem.id == new_id)
                            .values(answer=answer, analysis=analysis)
                        )

                label = {
                    "problem": "原题答案",
                    "bank": f"题库 #{matched_id or linked_id}",
                    "ai": "AI 策略解",
                }.get(source, str(source))
                entries.append(
                    {
                        "index": i,
                        "problem_id": linked_id or matched_id,
                        "content": content,
                        "answer": answer,
                        "analysis": analysis,
                        "source": source,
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
                        content=e["content"],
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
