from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db import get_db
from app.models import KnowledgePoint, Problem, QuestionType, Technique
from app.models.technique import REVIEW_STATUSES
from app.schemas.technique import TechniqueCreate, TechniqueOut, TechniqueUpdate
from app.services import problems as problem_service
from app.services.strategy_extract import extract_from_problem, resynthesize

router = APIRouter()

_LOAD = (
    selectinload(Technique.knowledge_points),
    selectinload(Technique.question_types),
    selectinload(Technique.problems),
)


def _to_out(t: Technique) -> TechniqueOut:
    return TechniqueOut(
        id=t.id,
        name=t.name,
        category=t.category,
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
    """从一道题的解析中提取候选策略。

    与已有策略是同一方法 → 只追加支持案例（不重复建）；
    否则新建候选策略（pending_review）并关联原题。
    """
    problem = await problem_service.get_problem(db, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="题目不存在")

    existing = list(
        (
            await db.scalars(
                select(Technique)
                .options(selectinload(Technique.problems))
                .order_by(Technique.id)
            )
        ).all()
    )
    by_name = {t.name: t for t in existing}

    candidates = await extract_from_problem(problem, [t.name for t in existing])
    created: list[Technique] = []
    merged: list[dict] = []
    skipped: list[dict] = []
    for c in candidates:
        name = (c.get("name") or "").strip()
        scope = c.get("scope") or ""
        if not name or scope == "only_this":
            skipped.append(
                {"name": c.get("name"), "scope": scope, "reason": c.get("scope_reason")}
            )
            continue

        matched_name = c.get("matched_strategy")
        target = by_name.get(matched_name) if matched_name else None
        if target is not None:
            if problem not in target.problems:
                target.problems.append(problem)
            merged.append({"id": target.id, "name": target.name})
            continue

        technique = Technique(
            name=name,
            category="通用方法" if scope == "general" else "特定技巧",
            recognition_features=c.get("recognition_features"),
            applicability_conditions=c.get("applicability_conditions"),
            core_strategy=c.get("core_strategy"),
            steps=c.get("steps"),
            pitfalls=c.get("pitfalls"),
            review_status="pending_review",
        )
        technique.problems = [problem]
        technique.knowledge_points = problem.knowledge_points
        technique.question_types = problem.question_types
        db.add(technique)
        created.append(technique)

    await db.commit()
    return {
        "created": [{"id": t.id, "name": t.name, "category": t.category} for t in created],
        "merged": merged,
        "skipped": skipped,
    }


@router.post("/{technique_id}/resynthesize", response_model=TechniqueOut)
async def resynthesize_endpoint(technique_id: int, db: AsyncSession = Depends(get_db)):
    """基于所有支持案例，重新归纳这条策略（版本 +1，回到待审核）。"""
    technique = await _get(db, technique_id)
    if technique is None:
        raise HTTPException(status_code=404, detail="策略不存在")
    if not technique.problems:
        raise HTTPException(status_code=400, detail="该策略还没有支持案例，无法归纳")

    problems = list(
        (
            await db.scalars(
                select(Problem)
                .where(Problem.id.in_([p.id for p in technique.problems]))
                .options(selectinload(Problem.solutions))
            )
        ).all()
    )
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
