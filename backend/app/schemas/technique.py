from datetime import datetime

from pydantic import BaseModel, ConfigDict


class TechniqueCreate(BaseModel):
    name: str
    recognition_features: str | None = None
    applicability_conditions: str | None = None
    core_strategy: str | None = None
    steps: str | None = None
    limitations: str | None = None
    pitfalls: str | None = None


class TechniqueUpdate(BaseModel):
    name: str | None = None
    recognition_features: str | None = None
    applicability_conditions: str | None = None
    core_strategy: str | None = None
    steps: str | None = None
    limitations: str | None = None
    pitfalls: str | None = None


class TechniqueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    recognition_features: str | None
    applicability_conditions: str | None
    core_strategy: str | None
    steps: str | None
    limitations: str | None
    pitfalls: str | None
    created_at: datetime
    updated_at: datetime
