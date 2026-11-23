"""PDF 导入 API：analyze（解析） + commit（入库）。"""
import logging
import os
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import KnowledgePoint, QuestionType
from app.schemas.import_ import ImportCommitRequest
from app.schemas.problem import ProblemCreate, SolutionIn
from app.services.import_pipeline import analyze_pdf
from app.services.problems import create_problem

logger = logging.getLogger("import")
router = APIRouter()

UPLOAD_DIR = Path(__file__).resolve().parents[2] / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


async def _tag_names(db: AsyncSession) -> tuple[list[str], list[str]]:
    kps = (await db.scalars(select(KnowledgePoint.name))).all()
    qts = (await db.scalars(select(QuestionType.name))).all()
    return list(kps), list(qts)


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


@router.post("/analyze")
async def analyze(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="请上传 PDF 文件")

    safe_name = os.path.basename(file.filename)
    path = UPLOAD_DIR / safe_name
    path.write_bytes(await file.read())

    kp_names, qt_names = await _tag_names(db)
    result = await analyze_pdf(str(path), kp_names, qt_names)

    problems: list[dict] = []
    errors: list[dict] = []
    for r in result["results"]:
        if r.get("error"):
            errors.append({"page": r["page"], "error": r["error"]})
        for p in r["problems"]:
            p["source_page"] = r["page"]
            problems.append(p)

    problems = _dedupe(problems)
    return {"pages": result["pages"], "problems": problems, "errors": errors, "pdf_file": safe_name}


@router.post("/commit")
async def commit(req: ImportCommitRequest, db: AsyncSession = Depends(get_db)):
    kp_map = {k.name: k.id for k in (await db.scalars(select(KnowledgePoint))).all()}
    qt_map = {t.name: t.id for t in (await db.scalars(select(QuestionType))).all()}

    created = 0
    skipped = 0
    for item in req.problems:
        try:
            data = ProblemCreate(
                content=item.content,
                answer=item.answer,
                analysis=item.analysis,
                difficulty=max(1, min(5, item.difficulty or 3)),
                source_name=req.source_name,
                pdf_file=req.pdf_file,
                page_number=item.source_page,
                review_status="pending",
                knowledge_point_ids=[kp_map[n] for n in item.knowledge_points if n in kp_map],
                question_type_ids=[qt_map[n] for n in item.question_types if n in qt_map],
                solutions=[
                    SolutionIn(kind=s.kind, title=s.title, content=s.content)
                    for s in item.solutions
                    if s.content.strip()
                ],
            )
            await create_problem(db, data)
            created += 1
        except Exception:  # noqa: BLE001
            logger.exception("导入单题失败")
            skipped += 1

    return {"created": created, "skipped": skipped}
