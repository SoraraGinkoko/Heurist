from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

# 精简后的策略字段：name / category / recognition_features / applicability_conditions /
# core_strategy / steps / pitfalls / source / review_status + 关联
class TechniqueCreate(BaseModel):
    name: str
    category: str | None = None
    recognition_features: str | None = None
    applicability_conditions: str | None = None
    core_strategy: str | None = None
    steps: str | None = None
    pitfalls: str | None = None
    source: str | None = None
    review_status: str = "pending_review"
    knowledge_point_ids: list[int] = Field(default_factory=list)
    question_type_ids: list[int] = Field(default_factory=list)


class TechniqueUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    recognition_features: str | None = None
    applicability_conditions: str | None = None
    core_strategy: str | None = None
    steps: str | None = None
    pitfalls: str | None = None
    source: str | None = None
    review_status: str | None = None
    knowledge_point_ids: list[int] | None = None
    question_type_ids: list[int] | None = None


class TechniqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str | None
    recognition_features: str | None
    applicability_conditions: str | None
    core_strategy: str | None
    steps: str | None
    pitfalls: str | None
    source: str | None
    review_status: str
    created_at: datetime
    updated_at: datetime
    knowledge_point_ids: list[int] = Field(default_factory=list)
    question_type_ids: list[int] = Field(default_factory=list)
