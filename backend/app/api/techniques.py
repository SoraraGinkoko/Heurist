from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import Technique
from app.schemas.technique import TechniqueCreate, TechniqueOut, TechniqueUpdate

router = APIRouter()


@router.get("", response_model=list[TechniqueOut])
async def list_techniques(db: AsyncSession = Depends(get_db)):
    return list((await db.scalars(select(Technique).order_by(Technique.id))).all())


@router.post("", response_model=TechniqueOut, status_code=201)
async def create_technique(data: TechniqueCreate, db: AsyncSession = Depends(get_db)):
    technique = Technique(**data.model_dump())
    db.add(technique)
    await db.commit()
    await db.refresh(technique)
    return technique


@router.put("/{technique_id}", response_model=TechniqueOut)
async def update_technique(
    technique_id: int, data: TechniqueUpdate, db: AsyncSession = Depends(get_db)
):
    technique = await db.get(Technique, technique_id)
    if technique is None:
        raise HTTPException(status_code=404, detail="技巧不存在")
    payload = data.model_dump(exclude_unset=True)
    for k, v in payload.items():
        setattr(technique, k, v)
    await db.commit()
    await db.refresh(technique)
    return technique


@router.delete("/{technique_id}", status_code=204)
async def delete_technique(technique_id: int, db: AsyncSession = Depends(get_db)):
    technique = await db.get(Technique, technique_id)
    if technique is None:
        raise HTTPException(status_code=404, detail="技巧不存在")
    await db.delete(technique)
    await db.commit()
