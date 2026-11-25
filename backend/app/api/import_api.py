"""PDF 导入 API：analyze（解析 + 页面截图） + commit（入库）。"""
import asyncio
import logging
import os
import re
import uuid
from pathlib import Path

import pymupdf
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Chapter, KnowledgePoint, Problem, QuestionType
from app.schemas.import_ import ImportCommitRequest
from app.schemas.problem import ProblemCreate, SolutionIn
from app.services.import_pipeline import analyze_markdown, analyze_pdf, flatten
from app.services.mineru_extract import extract_markdown, mineru_available
from app.services.problems import create_problem

logger = logging.getLogger("import")
router = APIRouter()

UPLOAD_DIR = Path(__file__).resolve().parents[2] / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


async def _tag_names(db: AsyncSession) -> tuple[list[str], list[str], list[str]]:
    kps = (await db.scalars(select(KnowledgePoint.name))).all()
    qts = (await db.scalars(select(QuestionType.name))).all()
    chapters = (await db.scalars(select(Chapter.name))).all()
    return list(kps), list(qts), list(chapters)


def _norm(content: str) -> str:
    t = (content or "").lower()
    for a, b in [
        ("\\displaystyle", ""),
        ("\\dfrac", "\\frac"),
        ("\\left", ""),
        ("\\right", ""),
        ("$", ""),
        (" ", ""),
        ("\n", ""),
    ]:
        t = t.replace(a, b)
    return t


def _dedupe(problems: list[dict]) -> list[dict]:
    import difflib

    kept: list[dict] = []
    for p in problems:
        n = _norm(p.get("content", ""))
        match = None
        for k in kept:
            if k.get("_norm") == n or difflib.SequenceMatcher(None, n, k["_norm"]).ratio() > 0.95:
                match = k
                break
        if match is None:
            p["_norm"] = n
            kept.append(p)
        else:
            if p.get("answer") and not match.get("answer"):
                match["answer"] = p["answer"]
            if p.get("analysis") and not match.get("analysis"):
                match["analysis"] = p["analysis"]
            if p.get("solutions"):
                match.setdefault("solutions", []).extend(p.get("solutions", []))
    for k in kept:
        k.pop("_norm", None)
    return kept


# ============ 异步任务（进度条） ============

_tasks: dict[str, dict] = {}


def _render_pages(doc, upload_dir: Path) -> None:
    for i in range(doc.page_count):
        pix = doc[i].get_pixmap(dpi=150)
        pix.save(str(upload_dir / f"p{i + 1:03d}.png"))


async def _run_analyze_task(
    task_id: str,
    pdf_path: Path,
    kp_names: list[str],
    qt_names: list[str],
) -> None:
    task = _tasks[task_id]

    def set_progress(progress: int, stage: str) -> None:
        task["progress"] = progress
        task["stage"] = stage

    try:
        problems: list[dict] = []
        errors: list[dict] = []
        set_progress(5, "MinerU 解析中…")

        if mineru_available():
            try:
                md = await asyncio.to_thread(extract_markdown, str(pdf_path))
                set_progress(35, "MinerU 完成，正在切分题目…")

                def on_batch(done: int, total: int, qn: int) -> None:
                    pct = 35 + int(60 * (done / max(1, total)))
                    set_progress(min(95, pct), f"DeepSeek 结构化 {done}/{total} 批（共 {qn} 题）")

                problems = await analyze_markdown(md, kp_names, qt_names, progress_cb=on_batch, chapter_names=chapter_names)
            except Exception as exc:  # noqa: BLE001
                logger.exception("MinerU 解析失败，回退到文本提取")
                errors.append({"page": 0, "error": f"MinerU 失败：{exc}"})
                set_progress(40, "回退到文本提取…")
                result = await analyze_pdf(str(pdf_path), kp_names, qt_names)
                problems = flatten(result)
                errors += [{"page": r["page"], "error": r["error"]} for r in result["results"] if r.get("error")]
        else:
            result = await analyze_pdf(str(pdf_path), kp_names, qt_names)
            problems = flatten(result)
            errors += [{"page": r["page"], "error": r["error"]} for r in result["results"] if r.get("error")]

        set_progress(97, "去重整理…")
        problems = _dedupe(problems)
        task["problems"] = problems
        task["errors"] = errors
        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = "完成"
    except Exception as exc:  # noqa: BLE001
        logger.exception("导入任务失败")
        task["status"] = "error"
        task["error"] = str(exc)
        task["stage"] = "失败"


@router.post("/analyze-async")
async def analyze_async(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="请上传 PDF 文件")

    upload_id = uuid.uuid4().hex
    upload_dir = UPLOAD_DIR / upload_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = upload_dir / "original.pdf"
    pdf_path.write_bytes(await file.read())

    doc = pymupdf.open(pdf_path)
    await asyncio.to_thread(_render_pages, doc, upload_dir)

    kp_names, qt_names, chapter_names = await _tag_names(db)
    task_id = uuid.uuid4().hex
    _tasks[task_id] = {
        "status": "running",
        "progress": 0,
        "stage": "排队中",
        "problems": None,
        "errors": [],
        "error": None,
    }
    asyncio.create_task(_run_analyze_task(task_id, pdf_path, kp_names, qt_names))

    return {
        "task_id": task_id,
        "upload_id": upload_id,
        "pages": doc.page_count,
        "pdf_file": os.path.basename(file.filename),
    }


@router.get("/progress/{task_id}")
async def progress(task_id: str):
    task = _tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {
        "status": task["status"],
        "progress": task["progress"],
        "stage": task["stage"],
        "problems": task.get("problems"),
        "errors": task.get("errors", []),
        "error": task.get("error"),
    }


@router.post("/analyze")
async def analyze(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="请上传 PDF 文件")

    upload_id = uuid.uuid4().hex
    upload_dir = UPLOAD_DIR / upload_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = upload_dir / "original.pdf"
    pdf_path.write_bytes(await file.read())

    # 渲染每页为 PNG（供审核界面左侧对照）
    doc = pymupdf.open(pdf_path)
    for i in range(doc.page_count):
        pix = doc[i].get_pixmap(dpi=150)
        pix.save(str(upload_dir / f"p{i + 1:03d}.png"))
    logger.info("upload %s: %d pages rendered", upload_id, doc.page_count)

    kp_names, qt_names, chapter_names = await _tag_names(db)
    errors: list[dict] = []

    if mineru_available():
        try:
            md = await asyncio.to_thread(extract_markdown, str(pdf_path))
            problems = await analyze_markdown(md, kp_names, qt_names, chapter_names=chapter_names)
            logger.info("upload %s: MinerU -> %d problems", upload_id, len(problems))
        except Exception as e:  # noqa: BLE001
            logger.exception("MinerU 解析失败，回退到文本提取")
            errors.append({"page": 0, "error": f"MinerU 失败：{e}"})
            result = await analyze_pdf(str(pdf_path), kp_names, qt_names)
            problems = flatten(result)
            errors += [{"page": r["page"], "error": r["error"]} for r in result["results"] if r.get("error")]
    else:
        result = await analyze_pdf(str(pdf_path), kp_names, qt_names)
        problems = flatten(result)
        errors += [{"page": r["page"], "error": r["error"]} for r in result["results"] if r.get("error")]

    problems = _dedupe(problems)

    return {
        "upload_id": upload_id,
        "pdf_file": os.path.basename(file.filename),
        "pages": doc.page_count,
        "problems": problems,
        "errors": errors,
    }


_NOISE_CONTENT_RE = re.compile(r"^[\s\d\.．、（）()分\-—_]*$")


def _is_valid_content(content: str) -> bool:
    c = (content or "").strip()
    if len(c) < 6:
        return False
    return not _NOISE_CONTENT_RE.match(c)


@router.post("/commit")
async def commit(req: ImportCommitRequest, db: AsyncSession = Depends(get_db)):
    from app.services.dedup import normalize

    kp_map = {k.name: k.id for k in (await db.scalars(select(KnowledgePoint))).all()}
    qt_map = {t.name: t.id for t in (await db.scalars(select(QuestionType))).all()}
    chapter_map = {c.name: c for c in (await db.scalars(select(Chapter))).all()}

    # 同一来源已入库的题：重复「确认入库」时跳过，但补上卷内序号（seq）
    existing: dict[str, int] = {}
    if req.source_name:
        rows = (
            await db.execute(
                select(Problem.id, Problem.content).where(Problem.source_name == req.source_name)
            )
        ).all()
        existing = {normalize(c or ""): pid for pid, c in rows}

    created = 0
    skipped = 0
    created_ids: list[int] = []
    for idx, item in enumerate(req.problems, 1):
        if not _is_valid_content(item.content):
            skipped += 1
            continue
        key = normalize(item.content)
        if key and key in existing:
            dup_id = existing[key]
            if dup_id > 0:
                await db.execute(update(Problem).where(Problem.id == dup_id).values(seq=idx))
            skipped += 1
            continue
        try:
            data = ProblemCreate(
                content=item.content,
                answer=item.answer,
                analysis=item.analysis,
                difficulty=max(1, min(5, item.difficulty or 3)),
                source_name=req.source_name,
                pdf_file=req.pdf_file,
                page_number=item.source_page,
                seq=idx,
                review_status="pending",
                solution_source="source",
                subject_id=(
                    chapter_map[item.chapter].subject_id
                    if item.chapter and item.chapter in chapter_map
                    else None
                ),
                chapter_id=(
                    chapter_map[item.chapter].id
                    if item.chapter and item.chapter in chapter_map
                    else None
                ),
                knowledge_point_ids=[kp_map[n] for n in item.knowledge_points if n in kp_map],
                question_type_ids=[qt_map[n] for n in item.question_types if n in qt_map],
                solutions=[
                    SolutionIn(kind=s.kind, title=s.title, content=s.content)
                    for s in item.solutions
                    if s.content.strip()
                ],
            )
            problem = await create_problem(db, data)
            existing[key] = problem.id
            created_ids.append(problem.id)
            created += 1
        except Exception:  # noqa: BLE001
            logger.exception("导入单题失败")
            skipped += 1

    return {"created": created, "skipped": skipped, "problem_ids": created_ids}
