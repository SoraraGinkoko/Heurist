from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TechniqueCreate(BaseModel):
    name: str
    category: str | None = None
    level: str = "specific"
    recognition_features: str | None = None
    applicability_conditions: str | None = None
    core_strategy: str | None = None
    steps: str | None = None
    pitfalls: str | None = None
    review_status: str = "pending_review"
    knowledge_point_ids: list[int] = Field(default_factory=list)
    question_type_ids: list[int] = Field(default_factory=list)


class TechniqueUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    level: str | None = None
    recognition_features: str | None = None
    applicability_conditions: str | None = None
    core_strategy: str | None = None
    steps: str | None = None
    pitfalls: str | None = None
    review_status: str | None = None
    knowledge_point_ids: list[int] | None = None
    question_type_ids: list[int] | None = None


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    evidence_type: str
    question_id: int | None
    chunk_id: int | None
    weight: float
    evidence_role: str
    review_status: str


class TechniqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str | None
    level: str = "specific"
    recognition_features: str | None
    applicability_conditions: str | None
    core_strategy: str | None
    steps: str | None
    pitfalls: str | None
    review_status: str
    version: int = 1
    created_at: datetime
    updated_at: datetime
    knowledge_point_ids: list[int] = Field(default_factory=list)
    question_type_ids: list[int] = Field(default_factory=list)
    problem_ids: list[int] = Field(default_factory=list)
    evidence: list[EvidenceOut] = Field(default_factory=list)
