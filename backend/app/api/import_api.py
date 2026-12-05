"""导入入库 API：把审核区确认的题目提交进题库（提交即定稿）。"""
import logging
import re

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Chapter, Document, KnowledgePoint, Problem, ProblemSource, QuestionType
from app.schemas.import_ import ImportCommitRequest
from app.schemas.problem import ProblemCreate, SolutionIn
from app.services.problems import create_problem

logger = logging.getLogger("import")
router = APIRouter()

_NOISE_CONTENT_RE = re.compile(r"^[\s\d\.．、（）()分\-—_]*$")


def _is_valid_content(content: str) -> bool:
    c = (content or "").strip()
    if len(c) < 6:
        return False
    return not _NOISE_CONTENT_RE.match(c)


@router.post("/commit")
async def commit(req: ImportCommitRequest, db: AsyncSession = Depends(get_db)):
    """提交即定稿：该来源的题 = 本次提交的这批。

    - 删除该来源里「不在本批次」的旧题（deleted）
    - 本批次：同源已有→跳过；跨源命中→跳过+关联；否则新建
    - 回写文档的 problems_json（答案册的唯一真相）
    """
    from app.services.answer_resolve import find_bank_match_by_content
    from app.services.dedup import normalize

    kp_map = {k.name: k.id for k in (await db.scalars(select(KnowledgePoint))).all()}
    qt_map = {t.name: t.id for t in (await db.scalars(select(QuestionType))).all()}
    chapter_map = {c.name: c for c in (await db.scalars(select(Chapter))).all()}

    # 本批次（归一化去重保序）
    batch: dict[str, object] = {}
    for item in req.problems:
        if not _is_valid_content(item.content):
            continue
        key = normalize(item.content)
        if key and key not in batch:
            batch[key] = item

    # 1) 清理：删除该来源里不在本批次的旧题
    deleted = 0
    if req.source_name:
        rows = (
            await db.execute(
                select(Problem.id, Problem.content).where(Problem.source_name == req.source_name)
            )
        ).all()
        for pid, content in rows:
            if normalize(content or "") not in batch:
                await db.execute(delete(Problem).where(Problem.id == pid))
                deleted += 1

    # 2) 本源已存在的题（跳过 + 补全）
    same_source: dict[str, Problem] = {}
    if req.source_name:
        for p in (
            await db.scalars(select(Problem).where(Problem.source_name == req.source_name))
        ).all():
            same_source[normalize(p.content or "")] = p

    created = 0
    skipped = 0
    linked = 0
    filled_count = 0
    created_ids: list[int] = []

    async def _link_source(problem_id: int, source_name: str | None, number, seq) -> None:
        """记录「这道题属于这份试卷」；同来源同题不重复插入。"""
        if not source_name:
            return
        exists = await db.scalar(
            select(ProblemSource.id).where(
                ProblemSource.problem_id == problem_id,
                ProblemSource.source_name == source_name,
            )
        )
        if exists is None:
            db.add(
                ProblemSource(problem_id=problem_id, source_name=source_name, number=number, seq=seq)
            )

    def _fill(problem: Problem, item) -> bool:
        """旧题缺答案/解析、新题有 → 补上（不覆盖已有内容）。"""
        changed = False
        if item.answer and not (problem.answer or "").strip():
            problem.answer = item.answer
            changed = True
        if item.analysis and not (problem.analysis or "").strip():
            problem.analysis = item.analysis
            changed = True
        if changed:
            db.add(problem)
        return changed

    for idx, (key, item) in enumerate(batch.items(), 1):
        same = same_source.get(key)
        if same is not None:
            if _fill(same, item):
                filled_count += 1
            await _link_source(same.id, req.source_name, item.number, idx)
            skipped += 1
            continue
        match = await find_bank_match_by_content(db, item.content)
        if match is not None:
            linked += 1
            if _fill(match, item):
                filled_count += 1
            await _link_source(match.id, req.source_name, item.number, idx)
            skipped += 1
            continue
        try:
            data = ProblemCreate(
                content=item.content,
                number=item.number,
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
                knowledge_point_ids=list(
                    dict.fromkeys(kp_map[n] for n in item.knowledge_points if n in kp_map)
                ),
                question_type_ids=list(
                    dict.fromkeys(qt_map[n] for n in item.question_types if n in qt_map)
                ),
                solutions=[
                    SolutionIn(kind=s.kind, title=s.title, content=s.content)
                    for s in item.solutions
                    if s.content.strip()
                ],
            )
            problem = await create_problem(db, data)
            await _link_source(problem.id, req.source_name, item.number, idx)
            created_ids.append(problem.id)
            created += 1
        except Exception:  # noqa: BLE001
            logger.exception("导入单题失败")
            skipped += 1

    # 3) 回写 problems_json = 本批次（答案册唯一真相）
    if req.document_id:
        doc = await db.get(Document, req.document_id)
        if doc is not None:
            doc.problems_json = [item.model_dump() for _, item in batch.items()]

    await db.commit()
    return {
        "created": created,
        "skipped": skipped,
        "linked": linked,
        "deleted": deleted,
        "filled": filled_count,
        "problem_ids": created_ids,
    }
