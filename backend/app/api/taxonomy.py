from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Chapter, KnowledgePoint, QuestionType, Subject
from app.schemas.taxonomy import (
    ChapterCreate,
    ChapterOut,
    KnowledgePointCreate,
    KnowledgePointOut,
    QuestionTypeCreate,
    QuestionTypeOut,
    SubjectCreate,
    SubjectOut,
)

router = APIRouter()


@router.get("/subjects", response_model=list[SubjectOut])
async def list_subjects(db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(Subject).order_by(Subject.sort_order, Subject.id))).all())


@router.post("/subjects", response_model=SubjectOut, status_code=201)
async def create_subject(data: SubjectCreate, db: AsyncSession = Depends(get_db)):
    subject = Subject(**data.model_dump())
    db.add(subject)
    await db.commit()
    await db.refresh(subject)
    return subject


@router.get("/chapters", response_model=list[ChapterOut])
async def list_chapters(subject_id: int | None = None, db: AsyncSession = Depends(get_db)):
    stmt = select(Chapter).order_by(Chapter.sort_order, Chapter.id)
    if subject_id is not None:
        stmt = stmt.where(Chapter.subject_id == subject_id)
    return list((await db.scalars(stmt)).all())


@router.post("/chapters", response_model=ChapterOut, status_code=201)
async def create_chapter(data: ChapterCreate, db: AsyncSession = Depends(get_db)):
    chapter = Chapter(**data.model_dump())
    db.add(chapter)
    await db.commit()
    await db.refresh(chapter)
    return chapter


@router.get("/knowledge-points", response_model=list[KnowledgePointOut])
async def list_knowledge_points(
    chapter_id: int | None = None, db: AsyncSession = Depends(get_db)
):
    stmt = select(KnowledgePoint).order_by(KnowledgePoint.sort_order, KnowledgePoint.id)
    if chapter_id is not None:
        stmt = stmt.where(KnowledgePoint.chapter_id == chapter_id)
    return list((await db.scalars(stmt)).all())


@router.post("/knowledge-points", response_model=KnowledgePointOut, status_code=201)
async def create_knowledge_point(data: KnowledgePointCreate, db: AsyncSession = Depends(get_db)):
    kp = KnowledgePoint(**data.model_dump())
    db.add(kp)
    await db.commit()
    await db.refresh(kp)
    return kp


@router.delete("/knowledge-points/{kp_id}", status_code=204)
async def delete_knowledge_point(kp_id: int, db: AsyncSession = Depends(get_db)):
    kp = await db.get(KnowledgePoint, kp_id)
    if kp is None:
        raise HTTPException(status_code=404, detail="知识点不存在")
    await db.delete(kp)
    await db.commit()


@router.get("/question-types", response_model=list[QuestionTypeOut])
async def list_question_types(db: AsyncSession = Depends(get_db)):
    return list(
        (await db.scalars(select(QuestionType).order_by(QuestionType.sort_order, QuestionType.id))).all()
    )


@router.post("/question-types", response_model=QuestionTypeOut, status_code=201)
async def create_question_type(data: QuestionTypeCreate, db: AsyncSession = Depends(get_db)):
    qt = QuestionType(**data.model_dump())
    db.add(qt)
    await db.commit()
    await db.refresh(qt)
    return qt


@router.delete("/question-types/{qt_id}", status_code=204)
async def delete_question_type(qt_id: int, db: AsyncSession = Depends(get_db)):
    qt = await db.get(QuestionType, qt_id)
    if qt is None:
        raise HTTPException(status_code=404, detail="题型不存在")
    await db.delete(qt)
    await db.commit()
