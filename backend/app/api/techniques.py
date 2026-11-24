from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db import get_db
from app.models import KnowledgePoint, QuestionType, Technique
from app.models.technique import REVIEW_STATUSES
from app.schemas.technique import TechniqueCreate, TechniqueOut, TechniqueUpdate

router = APIRouter()

_LOAD = (selectinload(Technique.knowledge_points), selectinload(Technique.question_types))


def _to_out(t: Technique) -> TechniqueOut:
    return TechniqueOut(
        id=t.id,
        name=t.name,
        category=t.category,
        core_principle=t.core_principle,
        recognition_features=t.recognition_features,
        applicability_conditions=t.applicability_conditions,
        non_applicability=t.non_applicability,
        core_strategy=t.core_strategy,
        steps=t.steps,
        supporting_cases=t.supporting_cases,
        counterexamples=t.counterexamples,
        common_misuse=t.common_misuse,
        limitations=t.limitations,
        pitfalls=t.pitfalls,
        source=t.source,
        review_status=t.review_status,
        confidence=t.confidence,
        verification_records=t.verification_records,
        created_at=t.created_at,
        updated_at=t.updated_at,
        knowledge_point_ids=[k.id for k in t.knowledge_points],
        question_type_ids=[q.id for q in t.question_types],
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
