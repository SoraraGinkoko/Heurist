from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TechniqueCreate(BaseModel):
    name: str
    category: str | None = None
    core_principle: str | None = None
    recognition_features: str | None = None
    applicability_conditions: str | None = None
    non_applicability: str | None = None
    core_strategy: str | None = None
    steps: str | None = None
    supporting_cases: str | None = None
    counterexamples: str | None = None
    common_misuse: str | None = None
    limitations: str | None = None
    pitfalls: str | None = None
    source: str | None = None
    review_status: str = "pending_review"
    confidence: float = 0.5
    knowledge_point_ids: list[int] = Field(default_factory=list)
    question_type_ids: list[int] = Field(default_factory=list)


class TechniqueUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    core_principle: str | None = None
    recognition_features: str | None = None
    applicability_conditions: str | None = None
    non_applicability: str | None = None
    core_strategy: str | None = None
    steps: str | None = None
    supporting_cases: str | None = None
    counterexamples: str | None = None
    common_misuse: str | None = None
    limitations: str | None = None
    pitfalls: str | None = None
    source: str | None = None
    review_status: str | None = None
    confidence: float | None = None
    knowledge_point_ids: list[int] | None = None
    question_type_ids: list[int] | None = None


class TechniqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str | None
    core_principle: str | None
    recognition_features: str | None
    applicability_conditions: str | None
    non_applicability: str | None
    core_strategy: str | None
    steps: str | None
    supporting_cases: str | None
    counterexamples: str | None
    common_misuse: str | None
    limitations: str | None
    pitfalls: str | None
    source: str | None
    review_status: str
    confidence: float
    verification_records: str | None
    created_at: datetime
    updated_at: datetime
    knowledge_point_ids: list[int] = Field(default_factory=list)
    question_type_ids: list[int] = Field(default_factory=list)
