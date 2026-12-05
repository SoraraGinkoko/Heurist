from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.schemas.taxonomy import KnowledgePointOut, QuestionTypeOut
from app.schemas.technique import TechniqueOut


class SolutionIn(BaseModel):
    kind: str = "recommended"  # recommended | alternative
    title: str | None = None
    content: str
    is_verified: bool = False
    sort_order: int = 0


class SolutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    title: str | None
    content: str
    is_verified: bool
    feedback: str | None
    sort_order: int


class ProblemBase(BaseModel):
    content: str
    subject_id: int | None = None
    chapter_id: int | None = None
    difficulty: int = Field(default=3, ge=1, le=5)
    source_name: str | None = None
    pdf_file: str | None = None
    page_number: int | None = None
    seq: int | None = None
    number: int | None = None
    answer: str | None = None
    analysis: str | None = None
    review_status: str = "draft"
    is_favorite: bool = False
    note: str | None = None
    solution_source: str | None = None  # source | human | ai


class ProblemCreate(ProblemBase):
    knowledge_point_ids: list[int] = Field(default_factory=list)
    question_type_ids: list[int] = Field(default_factory=list)
    technique_ids: list[int] = Field(default_factory=list)
    solutions: list[SolutionIn] = Field(default_factory=list)


class ProblemUpdate(BaseModel):
    content: str | None = None
    subject_id: int | None = None
    chapter_id: int | None = None
    difficulty: int | None = Field(default=None, ge=1, le=5)
    source_name: str | None = None
    pdf_file: str | None = None
    page_number: int | None = None
    seq: int | None = None
    number: int | None = None
    answer: str | None = None
    analysis: str | None = None
    review_status: str | None = None
    is_favorite: bool | None = None
    note: str | None = None
    solution_source: str | None = None
    knowledge_point_ids: list[int] | None = None
    question_type_ids: list[int] | None = None
    technique_ids: list[int] | None = None
    solutions: list[SolutionIn] | None = None


class ProblemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int | None
    chapter_id: int | None
    content: str
    difficulty: int
    source_name: str | None
    pdf_file: str | None
    page_number: int | None
    seq: int | None = None
    number: int | None = None
    answer: str | None
    analysis: str | None
    review_status: str
    is_favorite: bool
    done_count: int = 0
    wrong_count: int = 0
    note: str | None
    strategy_analyzed: bool = False
    strategy_analyzed_at: datetime | None = None
    solution_source: str | None = None
    created_at: datetime
    updated_at: datetime
    solutions: list[SolutionOut] = Field(default_factory=list)
    knowledge_points: list[KnowledgePointOut] = Field(default_factory=list)
    question_types: list[QuestionTypeOut] = Field(default_factory=list)
    techniques: list[TechniqueOut] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def has_answer(self) -> bool:
        return bool(self.answer and self.answer.strip())

    @computed_field  # type: ignore[prop-decorator]
    @property
    def has_analysis(self) -> bool:
        return bool((self.analysis and self.analysis.strip()) or self.solutions)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def strategy_eligible(self) -> bool:
        """是否可作为策略分析材料：有解法（解析或 solutions）+ 不是 AI 生成。

        注意：不要求 answer 字段，因为策略提取需要的是「解法过程」。
        """
        return bool(self.has_analysis and (self.solution_source or "") != "ai")


class ProblemListOut(BaseModel):
    total: int
    items: list[ProblemOut]
