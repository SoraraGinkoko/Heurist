from pydantic import BaseModel, Field


class ImportSolution(BaseModel):
    kind: str = "recommended"
    title: str | None = None
    content: str


class ImportProblem(BaseModel):
    number: int | None = None
    content: str
    answer: str | None = None
    analysis: str | None = None
    solutions: list[ImportSolution] = Field(default_factory=list)
    difficulty: int = 3
    knowledge_points: list[str] = Field(default_factory=list)
    question_types: list[str] = Field(default_factory=list)
    chapter: str | None = None
    source_page: int | None = None
    confidence: float | None = None
    notes: str | None = None


class ImportCommitRequest(BaseModel):
    document_id: int | None = None
    source_name: str | None = None
    pdf_file: str | None = None
    problems: list[ImportProblem]
