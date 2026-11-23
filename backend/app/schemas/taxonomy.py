from pydantic import BaseModel, ConfigDict


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sort_order: int


class SubjectCreate(BaseModel):
    name: str
    sort_order: int = 0


class ChapterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    name: str
    sort_order: int


class ChapterCreate(BaseModel):
    subject_id: int
    name: str
    sort_order: int = 0


class KnowledgePointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    chapter_id: int
    parent_id: int | None
    name: str
    sort_order: int


class KnowledgePointCreate(BaseModel):
    chapter_id: int
    parent_id: int | None = None
    name: str
    sort_order: int = 0


class QuestionTypeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    parent_id: int | None
    name: str
    sort_order: int


class QuestionTypeCreate(BaseModel):
    parent_id: int | None = None
    name: str
    sort_order: int = 0
