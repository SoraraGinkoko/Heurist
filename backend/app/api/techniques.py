import asyncio
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db import SessionLocal, get_db
from app.services.task_store import TASKS as _TASK_STORE
from app.models import DocumentChunk, KnowledgePoint, Problem, QuestionType, Technique
from app.models.technique import REVIEW_STATUSES
from app.schemas.technique import (
    EvidenceOut,
    TechniqueCreate,
    TechniqueOut,
    TechniqueUpdate,
)
from app.services import problems as problem_service
from app.services.app_settings import get_all as get_app_settings
from app.services.lecture_extract import apply_lecture_strategies
from app.services.strategy_extract import (
    apply_review_verdict,
    extract_and_apply,
    resynthesize,
    review_strategy,
)

logger = logging.getLogger("techniques")

router = APIRouter()

_BATCH_TASKS = _TASK_STORE

_LOAD = (
    selectinload(Technique.knowledge_points),
    selectinload(Technique.question_types),
    selectinload(Technique.problems),
    selectinload(Technique.evidences),
)


def _to_out(t: Technique) -> TechniqueOut:
    return TechniqueOut(
        id=t.id,
        name=t.name,
        category=t.category,
        level=t.level,
        recognition_features=t.recognition_features,
        applicability_conditions=t.applicability_conditions,
        core_strategy=t.core_strategy,
        steps=t.steps,
        pitfalls=t.pitfalls,
        review_status=t.review_status,
        version=t.version,
        created_at=t.created_at,
        updated_at=t.updated_at,
        knowledge_point_ids=[k.id for k in t.knowledge_points],
        question_type_ids=[q.id for q in t.question_types],
        problem_ids=[p.id for p in t.problems],
        evidence=[EvidenceOut.model_validate(e) for e in t.evidences],
    )


async def _load_ids(db: AsyncSession, model, ids: list[int], label: str):
    if not ids:
        return []
    objs = list((await db.scalars(select(model).where(model.id.in_(ids)))).all())
    missing = set(ids) - {o.id for o in objs}
    if missing:
        raise HTTPException(status_code=404, detail=f"{label}不存在: {sorted(missing)}")
    return objs


async def _get(db: AsyncSession, technique_id: int):
    return await db.scalar(select(Technique).where(Technique.id == technique_id).options(*_LOAD))


async def _load_existing(db: AsyncSession) -> list[Technique]:
    return list(
        (
            await db.scalars(
                select(Technique)
                .options(selectinload(Technique.problems))
                .order_by(Technique.id)
            )
        ).all()
    )


async def _load_problems(db: AsyncSession, ids: list[int]) -> list[Problem]:
    if not ids:
        return []
    return list(
        (
            await db.scalars(
                select(Problem).where(Problem.id.in_(ids)).options(selectinload(Problem.solutions))
            )
        ).all()
    )


async def _auto_review_on(db: AsyncSession) -> bool:
    s = await get_app_settings(db)
    return s.get("ai_review_auto", "1") == "1"


@router.get("", response_model=list[TechniqueOut])
async def list_techniques(review_status: str | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(Technique).options(*_LOAD).order_by(Technique.id)
    if review_status:
        stmt = stmt.where(Technique.review_status == review_status)
    return [_to_out(t) for t in (await db.scalars(stmt)).all()]


@router.post("", response_model=TechniqueOut, status_code=201)
async def create_technique(data: TechniqueCreate, db: AsyncSession = Depends(get_db)):
    payload = data.model_dump(exclude={"knowledge_point_ids", "question_type_ids"})
    technique = Technique(**payload)
    technique.knowledge_points = await _load_ids(db, KnowledgePoint, data.knowledge_point_ids, "知识点")
    technique.question_types = await _load_ids(db, QuestionType, data.question_type_ids, "题型")
    db.add(technique)
    await db.commit()
    return _to_out(await _get(db, technique.id))


@router.put("/{technique_id}", response_model=TechniqueOut)
async def update_technique(
    technique_id: int, data: TechniqueUpdate, db: AsyncSession = Depends(get_db)
):
    technique = await _get(db, technique_id)
    if technique is None:
        raise HTTPException(status_code=404, detail="策略不存在")
    payload = data.model_dump(
        exclude_unset=True, exclude={"knowledge_point_ids", "question_type_ids"}
    )
    for k, v in payload.items():
        setattr(technique, k, v)
    if data.knowledge_point_ids is not None:
        technique.knowledge_points = await _load_ids(db, KnowledgePoint, data.knowledge_point_ids, "知识点")
    if data.question_type_ids is not None:
        technique.question_types = await _load_ids(db, QuestionType, data.question_type_ids, "题型")
    await db.commit()
    return _to_out(await _get(db, technique_id))


@router.post("/{technique_id}/review", response_model=TechniqueOut)
async def review_technique(technique_id: int, status: str, db: AsyncSession = Depends(get_db)):
    if status not in REVIEW_STATUSES:
        raise HTTPException(status_code=400, detail=f"非法审核状态：{status}")
    technique = await _get(db, technique_id)
    if technique is None:
        raise HTTPException(status_code=404, detail="策略不存在")
    technique.review_status = status
    await db.commit()
    return _to_out(await _get(db, technique_id))


@router.delete("/{technique_id}", status_code=204)
async def delete_technique(technique_id: int, db: AsyncSession = Depends(get_db)):
    technique = await _get(db, technique_id)
    if technique is None:
        raise HTTPException(status_code=404, detail="策略不存在")
    await db.delete(technique)
    await db.commit()


@router.post("/extract-from-problem/{problem_id}")
async def extract_from_problem_endpoint(problem_id: int, db: AsyncSession = Depends(get_db)):
    """从一道题的解析中提取候选策略（同一方法只追加案例）。"""
    problem = await problem_service.get_problem(db, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="题目不存在")

    existing = await _load_existing(db)
    result = await extract_and_apply(db, problem, existing, auto_review=await _auto_review_on(db))
    await db.commit()
    return {
        "created": [
            {"id": t.id, "name": t.name, "category": t.category} for t in result["created"]
        ],
        "merged": result["merged"],
        "skipped": result["skipped"],
    }


class BatchExtractRequest(BaseModel):
    problem_ids: list[int]
    skip_analyzed: bool = True  # 默认跳过已分析过的题，避免重复消耗


async def _run_batch(
    task_id: str, problem_ids: list[int], skip_analyzed: bool = True
) -> None:
    task = _BATCH_TASKS[task_id]
    total = len(problem_ids)
    created = 0
    merged = 0
    skipped = 0
    errors: list[dict] = []
    try:
        async with SessionLocal() as db:
            existing = await _load_existing(db)
            auto_review = (await get_app_settings(db)).get("ai_review_auto", "1") == "1"
            for i, pid in enumerate(problem_ids, 1):
                task["stage"] = f"分析 {i}/{total}（题目 #{pid}）"
                task["progress"] = int(100 * (i - 1) / total)
                try:
                    problem = await problem_service.get_problem(db, pid)
                    if problem is None:
                        errors.append({"problem_id": pid, "error": "题目不存在"})
                        continue
                    if skip_analyzed and problem.strategy_analyzed:
                        skipped += 1
                        continue
                    r = await extract_and_apply(db, problem, existing, auto_review=auto_review)
                    await db.commit()
                    created += len(r["created"])
                    merged += len(r["merged"])
                except Exception as e:  # noqa: BLE001
                    await db.rollback()
                    logger.exception("批量提取失败 problem=%s", pid)
                    errors.append({"problem_id": pid, "error": str(e)})
        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = "完成"
        task["result"] = {
            "created": created,
            "merged": merged,
            "skipped": skipped,
            "errors": errors,
        }
    except Exception as e:  # noqa: BLE001
        logger.exception("批量提取任务失败")
        task["status"] = "error"
        task["error"] = str(e)


@router.post("/extract-batch")
async def extract_batch(req: BatchExtractRequest):
    """批量分析一批题目的策略（后台任务 + 轮询）。"""
    if not req.problem_ids:
        raise HTTPException(status_code=400, detail="problem_ids 不能为空")
    task_id = uuid.uuid4().hex
    _BATCH_TASKS[task_id] = {
        "status": "running",
        "progress": 0,
        "stage": "准备中…",
        "total": len(req.problem_ids),
        "result": None,
        "error": None,
    }
    asyncio.create_task(_run_batch(task_id, req.problem_ids, req.skip_analyzed))
    return {"task_id": task_id, "total": len(req.problem_ids)}


@router.get("/extract-batch/progress/{task_id}")
async def extract_batch_progress(task_id: str):
    task = _BATCH_TASKS.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.post("/{technique_id}/resynthesize", response_model=TechniqueOut)
async def resynthesize_endpoint(technique_id: int, db: AsyncSession = Depends(get_db)):
    """基于所有支持案例，重新归纳这条策略（版本 +1，回到待审核）。"""
    technique = await _get(db, technique_id)
    if technique is None:
        raise HTTPException(status_code=404, detail="策略不存在")
    if not technique.problems:
        raise HTTPException(status_code=400, detail="该策略还没有支持案例，无法归纳")

    problems = await _load_problems(db, [p.id for p in technique.problems])
    result = await resynthesize(technique, problems, len(technique.problems))
    if not result.get("is_same", True):
        raise HTTPException(
            status_code=400, detail=f"案例并非同一方法：{result.get('reason', '')}"
        )

    # 只做增量修正：模型认为无实质变化时保持原样
    if result.get("changed", True):
        technique.name = result.get("name") or technique.name
        technique.recognition_features = (
            result.get("recognition_features") or technique.recognition_features
        )
        technique.applicability_conditions = (
            result.get("applicability_conditions") or technique.applicability_conditions
        )
        technique.core_strategy = result.get("core_strategy") or technique.core_strategy
        technique.steps = result.get("steps") or technique.steps
        technique.pitfalls = result.get("pitfalls") or technique.pitfalls
        technique.version = (technique.version or 1) + 1
        technique.review_status = "pending_review"
    await db.commit()
    return _to_out(await _get(db, technique_id))


@router.post("/{technique_id}/ai-review", response_model=TechniqueOut)
async def ai_review_one(technique_id: int, db: AsyncSession = Depends(get_db)):
    """让 AI 审核单条策略：高置信度直接批准/拒绝，否则留人工。"""
    technique = await _get(db, technique_id)
    if technique is None:
        raise HTTPException(status_code=404, detail="策略不存在")
    problems = await _load_problems(db, [p.id for p in technique.problems])
    if not problems:
        raise HTTPException(status_code=400, detail="该策略没有支持案例，无法审核")
    result = await review_strategy(technique, problems)
    apply_review_verdict(technique, result)
    await db.commit()
    return _to_out(await _get(db, technique_id))


class AiReviewRequest(BaseModel):
    ids: list[int] | None = None


_REVIEW_TASKS = _TASK_STORE


async def _run_ai_review(task_id: str, ids: list[int] | None) -> None:
    task = _REVIEW_TASKS[task_id]
    approved = rejected = pending = 0
    total = 0
    try:
        async with SessionLocal() as db:
            stmt = select(Technique).options(selectinload(Technique.problems))
            if ids:
                stmt = stmt.where(Technique.id.in_(ids))
            else:
                stmt = stmt.where(Technique.review_status == "pending_review")
            techniques = list((await db.scalars(stmt.order_by(Technique.id))).all())
            total = len(techniques)
            task["total"] = total
            for i, t in enumerate(techniques, 1):
                task["stage"] = f"审核 {i}/{total}（{t.name}）"
                task["progress"] = int(100 * (i - 1) / max(1, total))
                try:
                    problems = await _load_problems(db, [p.id for p in t.problems])
                    if not problems:
                        pending += 1
                        continue
                    result = await review_strategy(t, problems)
                    status = apply_review_verdict(t, result)
                    if status == "approved":
                        approved += 1
                    elif status == "rejected":
                        rejected += 1
                    else:
                        pending += 1
                    await db.commit()
                except Exception:  # noqa: BLE001
                    await db.rollback()
                    pending += 1
                    logger.exception("AI 审核失败 technique=%s", t.id)
        task["status"] = "done"
        task["progress"] = 100
        task["stage"] = "完成"
        task["result"] = {
            "approved": approved,
            "rejected": rejected,
            "pending": pending,
            "total": total,
        }
    except Exception as e:  # noqa: BLE001
        logger.exception("AI 审核任务失败")
        task["status"] = "error"
        task["error"] = str(e)


@router.post("/ai-review")
async def ai_review_batch(req: AiReviewRequest):
    """批量 AI 审核（默认审核全部待审核，后台任务 + 轮询）。"""
    task_id = uuid.uuid4().hex
    _REVIEW_TASKS[task_id] = {
        "status": "running",
        "progress": 0,
        "stage": "准备中…",
        "total": 0,
        "result": None,
        "error": None,
    }
    asyncio.create_task(_run_ai_review(task_id, req.ids))
    return {"task_id": task_id}


@router.get("/ai-review/progress/{task_id}")
async def ai_review_progress(task_id: str):
    task = _REVIEW_TASKS.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


LECTURE_CHUNK_TYPES = ("lecture_method", "definition", "theorem", "formula", "common_form")


@router.post("/extract-from-chunk/{chunk_id}")
async def extract_from_chunk_endpoint(chunk_id: int, db: AsyncSession = Depends(get_db)):
    """从讲义块提取策略（三级抽象 + 归并 + 写讲义证据）。"""
    chunk = await db.get(DocumentChunk, chunk_id)
    if chunk is None:
        raise HTTPException(status_code=404, detail="块不存在")
    existing = await _load_existing(db)
    result = await apply_lecture_strategies(db, chunk, existing)
    return {
        "created": [{"id": t.id, "name": t.name, "level": t.level} for t in result["created"]],
        "merged": result["merged"],
        "skipped": result["skipped"],
    }


@router.post("/extract-from-document/{document_id}")
async def extract_from_document_endpoint(
    document_id: int, db: AsyncSession = Depends(get_db)
):
    """批量：对文档中所有讲义类块提取策略。"""
    chunks = list(
        (
            await db.scalars(
                select(DocumentChunk)
                .where(
                    DocumentChunk.document_id == document_id,
                    DocumentChunk.primary_type.in_(LECTURE_CHUNK_TYPES),
                )
                .order_by(DocumentChunk.order_index)
            )
        ).all()
    )
    if not chunks:
        raise HTTPException(
            status_code=400,
            detail="该文档没有讲义类块（lecture_method/definition/theorem/formula）",
        )
    existing = await _load_existing(db)
    created = merged = skipped = 0
    for chunk in chunks:
        result = await apply_lecture_strategies(db, chunk, existing)
        created += len(result["created"])
        merged += len(result["merged"])
        skipped += len(result["skipped"])
    return {"chunks": len(chunks), "created": created, "merged": merged, "skipped": skipped}
